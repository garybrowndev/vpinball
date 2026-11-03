// license:GPLv3+

#include "core/stdafx.h"

#include "CuppedInsertsVisual.h"

#include "core/editablereg.h"
#include "math/Mesh.h"
#include "parts/Material.h"
#include "parts/pintable.h"
#include "parts/primitive.h"
#include "renderer/Renderer.h"
#include "renderer/Texture.h"

namespace
{
// Overlays float this far above the playfield (recess) or the surface they darken (wear rings), so they never fight
// it for depth. Both are far below what can be seen (0.25 VPU is about 0.13 mm).
constexpr float RecessLift = 0.25f;
constexpr float WearLift = 0.35f;
// The recess is rebuilt when the camera moves more than this (VPX units) or the depth changes
constexpr float RecessEyeTolerance = 2.f;

// Insert parts are the table's 3D parts lying over a cup: centered inside it, about its size, and with their top near
// the playfield surface (an insert plastic, its text overlay, its backing).
constexpr float PartMaxSizeRatio = 1.5f;  // part footprint over cup footprint, per axis
constexpr float PartMinSizeRatio = 0.4f;  // part's largest side over cup's largest side
const float PartMaxTop = MMTOVPU(3.f);    // top of the part, relative to the playfield
const float PartMinTop = MMTOVPU(-5.f);
const float PartMinBottom = MMTOVPU(-30.f);

float Cross(const Vertex2D& a, const Vertex2D& b, const Vertex2D& c) { return (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x); }

// Barycentric coordinates of p in triangle t, or false if p lies outside it
bool Barycentric(const Vertex2D t[3], const Vertex2D& p, float& w0, float& w1, float& w2)
{
   const float area = Cross(t[0], t[1], t[2]);
   if (fabsf(area) < 1e-9f)
      return false;
   w0 = Cross(t[1], t[2], p) / area;
   w1 = Cross(t[2], t[0], p) / area;
   w2 = 1.f - w0 - w1;
   constexpr float eps = -1e-4f;
   return w0 >= eps && w1 >= eps && w2 >= eps;
}

bool IsConvex(const vector<Vertex2D>& poly)
{
   int sign = 0;
   for (size_t i = 0, n = poly.size(); i < n; i++)
   {
      const float c = Cross(poly[i], poly[(i + 1) % n], poly[(i + 2) % n]);
      if (fabsf(c) < 1e-6f)
         continue;
      const int s = c > 0.f ? 1 : -1;
      if (sign != 0 && s != sign)
         return false;
      sign = s;
   }
   return sign != 0;
}

// Sutherland-Hodgman: the part of subject inside the convex polygon clip
vector<Vertex2D> ClipConvex(const vector<Vertex2D>& subject, const vector<Vertex2D>& clip)
{
   float area2 = 0.f;
   for (size_t i = 0, j = clip.size() - 1; i < clip.size(); j = i++)
      area2 += clip[j].x * clip[i].y - clip[i].x * clip[j].y;
   const float orient = area2 >= 0.f ? 1.f : -1.f; // inside is left of the edges for a positive area
   vector<Vertex2D> out = subject;
   for (size_t e = 0; e < clip.size() && !out.empty(); e++)
   {
      const Vertex2D& a = clip[e];
      const Vertex2D& b = clip[(e + 1) % clip.size()];
      const auto inside = [&](const Vertex2D& p) { return Cross(a, b, p) * orient >= 0.f; };
      const vector<Vertex2D> in = std::move(out);
      out.clear();
      for (size_t i = 0; i < in.size(); i++)
      {
         const Vertex2D& p = in[i];
         const Vertex2D& q = in[(i + 1) % in.size()];
         const bool pIn = inside(p), qIn = inside(q);
         if (pIn)
            out.push_back(p);
         if (pIn != qIn)
         {
            const float cp = Cross(a, b, p), cq = Cross(a, b, q);
            out.push_back(p + (q - p) * (cp / (cp - cq)));
         }
      }
   }
   return out;
}

// Per outline point, the horizontal unit vector pointing into the insert (average of the neighboring edges' inward normals)
vector<Vertex2D> InwardNormals(const vector<Vertex2D>& outline)
{
   float area2 = 0.f;
   for (size_t i = 0, j = outline.size() - 1; i < outline.size(); j = i++)
      area2 += outline[j].x * outline[i].y - outline[i].x * outline[j].y;
   const float sign = area2 >= 0.f ? 1.f : -1.f; // the interior lies left of the edges for a positive area
   const size_t n = outline.size();
   vector<Vertex2D> edgeNormals(n);
   for (size_t i = 0; i < n; i++)
   {
      const Vertex2D e = outline[(i + 1) % n] - outline[i];
      Vertex2D nrm(-e.y * sign, e.x * sign);
      const float len = nrm.Length();
      edgeNormals[i] = len > 0.f ? nrm * (1.f / len) : Vertex2D(0.f, 0.f);
   }
   vector<Vertex2D> normals(n);
   for (size_t i = 0; i < n; i++)
   {
      Vertex2D nrm = edgeNormals[i] + edgeNormals[(i + n - 1) % n];
      const float len = nrm.Length();
      normals[i] = len > 0.f ? nrm * (1.f / len) : edgeNormals[i];
   }
   return normals;
}

Vertex3D_NoTex2 MakeVertex(const float x, const float y, const float z, const float nx, const float ny, const float nz)
{
   Vertex3D_NoTex2 v;
   v.x = x;
   v.y = y;
   v.z = z;
   v.nx = nx;
   v.ny = ny;
   v.nz = nz;
   v.tu = 0.f;
   v.tv = 0.f;
   return v;
}
}

CuppedInsertsVisual::CuppedInsertsVisual(PinTable* const table, const CuppedInserts& cups)
   : m_table(table)
   , m_cups(cups)
{
   const vector<CuppedInserts::Cup>& cupList = cups.GetCups();
   m_cupVisuals.resize(cupList.size());
   m_appliedDip.assign(cupList.size(), false);

   // Where is the playfield see-through? Its mesh may have no surface over the inserts, or its image may be
   // transparent there. Only 8 bit alpha images are inspected (the common case for playfield artwork).
   // The flat triangles of the playfield mesh (at height 0), with their texture coordinates
   for (IEditable* const pe : table->GetParts())
   {
      if (pe->GetItemType() != eItemPrimitive || !static_cast<Primitive*>(pe)->IsPlayfield())
         continue;
      Primitive* const playfield = static_cast<Primitive*>(pe);
      const Matrix3D& world = playfield->RecalculateMatrices();
      const Mesh& mesh = playfield->m_mesh;
      for (size_t t = 0; t + 2 < mesh.m_indices.size(); t += 3)
      {
         SurfaceTriangle tri;
         bool flat = true;
         for (int k = 0; k < 3; k++)
         {
            const Vertex3D_NoTex2& mv = mesh.m_vertices[mesh.m_indices[t + k]];
            const Vertex3Ds v = world.MultiplyVectorNoPerspective(Vertex3Ds(mv.x, mv.y, mv.z));
            flat &= fabsf(v.z) < 0.5f;
            tri.p[k] = Vertex2D(v.x, v.y);
            tri.uv[k] = Vertex2D(mv.tu, mv.tv);
         }
         if (flat)
            m_playfieldSurface.push_back(tri);
      }
      break;
   }
   PLOGI << "Cupped inserts: playfield mesh has " << m_playfieldSurface.size() << " surface triangles";
   std::shared_ptr<const BaseTexture> pfBitmap;
   if (Texture* const image = table->GetImage(table->m_image); image && !image->IsOpaque())
   {
      pfBitmap = image->GetRawBitmap(false, 0);
      if (pfBitmap && pfBitmap->m_format != BaseTexture::RGBA && pfBitmap->m_format != BaseTexture::SRGBA)
         pfBitmap = nullptr;
   }
   const auto imageAlphaAt = [&](const Vertex2D& p)
   {
      const float u = (p.x - table->m_left) / (table->m_right - table->m_left), v = (p.y - table->m_top) / (table->m_bottom - table->m_top);
      const int w = (int)pfBitmap->width(), h = (int)pfBitmap->height();
      const int px = clamp((int)(u * (float)w), 0, w - 1), py = clamp((int)(v * (float)h), 0, h - 1);
      return static_cast<const uint8_t*>(pfBitmap->datac())[((size_t)py * w + px) * 4 + 3];
   };

   // The table's 3D parts, with their footprint
   struct PartBounds
   {
      Primitive* part;
      FRect3D bounds;
      bool taken = false;
   };
   vector<PartBounds> parts;
   for (IEditable* const pe : table->GetParts())
   {
      if (pe->GetItemType() != eItemPrimitive)
         continue;
      Primitive* const prim = static_cast<Primitive*>(pe);
      if (prim->IsPlayfield() || !prim->m_d.m_visible)
         continue;
      vector<Vertex3Ds> corners;
      prim->GetBoundingVertices(corners, nullptr);
      if (corners.empty())
         continue;
      FRect3D b(FLT_MAX, -FLT_MAX, FLT_MAX, -FLT_MAX, FLT_MAX, -FLT_MAX);
      for (const Vertex3Ds& c : corners)
         b.Extend(FRect3D(c.x, c.x, c.y, c.y, c.z, c.z));
      parts.push_back({ prim, b });
   }

   for (size_t i = 0; i < cupList.size(); i++)
   {
      const CuppedInserts::Cup& cup = cupList[i];
      CupVisual& cv = m_cupVisuals[i];

      string hole = "none"s;
      float w0, w1, w2;
      if (!m_playfieldSurface.empty()
         && std::ranges::none_of(m_playfieldSurface, [&](const SurfaceTriangle& t) { return Barycentric(t.p, cup.center, w0, w1, w2); }))
         hole = "playfield mesh"s;
      else if (pfBitmap && imageAlphaAt(cup.center) < 128)
         hole = "playfield image"s;
      cv.hasHole = hole != "none";

      const float cupW = cup.fullBounds.right - cup.fullBounds.left, cupH = cup.fullBounds.bottom - cup.fullBounds.top;
      cv.top = -FLT_MAX;
      string partNames;
      for (PartBounds& p : parts)
      {
         if (p.taken)
            continue;
         const FRect3D& b = p.bounds;
         const float w = b.right - b.left, h = b.bottom - b.top;
         if (w > cupW * PartMaxSizeRatio + 1.f || h > cupH * PartMaxSizeRatio + 1.f || max(w, h) < max(cupW, cupH) * PartMinSizeRatio)
            continue;
         if (b.zhigh > PartMaxTop || b.zhigh < PartMinTop || b.zlow < PartMinBottom)
            continue;
         if (!m_cups.Contains((int)i, (b.left + b.right) * 0.5f, (b.top + b.bottom) * 0.5f))
            continue;
         p.taken = true;
         cv.parts.push_back({ p.part, p.part->m_d.m_vPosition.z });
         cv.top = max(cv.top, b.zhigh);
         m_hasStaticInsertParts |= p.part->m_d.m_staticRendering;
         partNames += (partNames.empty() ? ""s : ", "s) + MakeString(p.part->m_wzName);
      }
      if (cv.parts.empty())
         cv.top = 0.f;
      cv.convex = IsConvex(cup.outline);
      PLOGI << "Cupped inserts: insert '" << cup.name << "' look: hole in " << hole << ", " << cv.parts.size() << " insert parts" << (partNames.empty() ? ""s : " (" + partNames + ')')
            << (cv.CanDip() ? ", dips its insert parts"s : cv.convex ? ", painted: recess overlay"s : ", painted and not convex: shading only"s);
   }

   // Materials for the added parts, registered with the table for the lifetime of the session
   m_rimMaterial = new Material();
   m_rimMaterial->m_name = "CuppedInsertRim"s;
   m_rimMaterial->m_cBase = RGB(150, 108, 70); // bare wood edge of the cut, darkened toward the bottom by the normals
   m_rimMaterial->m_cGlossy = RGB(24, 24, 24);
   m_rimMaterial->m_fRoughness = 0.4f;
   m_rimMaterial->m_fWrapLighting = 0.3f;
   m_rimMaterial->m_fEdge = 0.6f;
   table->AddMaterial(m_rimMaterial);
   // Pure black, drawn unlit (see CreatePart): blending it in only ever darkens. A lit dark color would come out
   // lighter than a black playfield.
   m_wearMaterial = new Material();
   m_wearMaterial->m_name = "CuppedInsertWear"s;
   m_wearMaterial->m_cBase = 0;
   m_wearMaterial->m_cGlossy = 0;
   m_wearMaterial->m_cClearcoat = 0;
   m_wearMaterial->m_fRoughness = 0.f;
   m_wearMaterial->m_bOpacityActive = true;
   m_wearMaterial->m_fOpacity = 0.1f;
   m_wearMaterial->m_fEdgeAlpha = 0.f;
   table->AddMaterial(m_wearMaterial);
   table->SetupLookUpTables(true); // materials are looked up through a map built at startup

   m_rim.part = CreatePart(L"CuppedInsertRim"s, m_rimMaterial->m_name, false);
   for (int g = 0; g < 2; g++)
      for (int b = 0; b < WearBands; b++)
      {
         m_wear[g][b].part = CreatePart(g == Dip ? L"CuppedInsertWearDip"s : L"CuppedInsertWearFlat"s, m_wearMaterial->m_name, true);
         if (m_wear[g][b].part)
            m_wear[g][b].part->m_d.m_disableLightingTop = 1.f;
      }
   // The recess floor shows the playfield itself: same image and material as the playfield.
   // The recess parts do not write depth: the insert lights draw their glow just above the playfield, below the
   // overlay, and would otherwise be hidden by it (lit inserts showed dark).
   m_recessFloor.part = CreatePart(L"CuppedInsertRecessFloor"s, table->m_playfieldMaterial, false);
   if (m_recessFloor.part)
   {
      m_recessFloor.part->m_d.m_szImage = table->m_image;
      m_recessFloor.part->m_d.m_useDepthMask = false;
   }
   m_recessWall.part = CreatePart(L"CuppedInsertRecessWall"s, m_rimMaterial->m_name, false);
   if (m_recessWall.part)
      m_recessWall.part->m_d.m_useDepthMask = false;

   const vector<bool> active = GetActive();
   BuildMeshes(active, false);
   BuildRecess(active, 0.f, false); // empty until the camera is known (first frame)
}

vector<bool> CuppedInsertsVisual::GetActive() const
{
   vector<bool> active(m_cupVisuals.size());
   for (size_t i = 0; i < active.size(); i++)
      active[i] = m_cups.IsActive((int)i);
   return active;
}

Vertex2D CuppedInsertsVisual::PlayfieldUV(const Vertex2D& p) const
{
   // Interpolate the playfield mesh's own texture coordinates, so any artwork mapping is honored
   float w0, w1, w2;
   for (const SurfaceTriangle& t : m_playfieldSurface)
      if (Barycentric(t.p, p, w0, w1, w2))
         return t.uv[0] * w0 + t.uv[1] * w1 + t.uv[2] * w2;
   // Not over the mesh surface: the implicit playfield's mapping, the artwork stretched over the table
   return Vertex2D((p.x - m_table->m_left) / (m_table->m_right - m_table->m_left), (p.y - m_table->m_top) / (m_table->m_bottom - m_table->m_top));
}

void CuppedInsertsVisual::SetEye(const Vertex3Ds& eye)
{
   m_eye = eye;
   const bool first = !m_hasEye;
   m_hasEye = true;
   if (first || (eye - m_recessEye).Length() > RecessEyeTolerance)
      Update();
}

void CuppedInsertsVisual::BuildRecess(const vector<bool>& active, const float depth, const bool live)
{
   m_recessActive = active;
   m_recessDepth = depth;
   m_recessSize = m_cups.GetSize();
   m_recessProfile = m_cups.GetProfile();
   m_recessEye = m_eye;
   const vector<CuppedInserts::Cup>& cupList = m_cups.GetCups();
   Mesh floorMesh, wallMesh;
   if (depth > 0.f && m_hasEye && m_eye.z > 1.f)
      for (size_t i = 0; i < cupList.size(); i++)
      {
         const CupVisual& cv = m_cupVisuals[i];
         if (!active[i] || cv.CanDip() || !cv.convex)
            continue;
         if (m_recessProfile != CuppedInserts::Profile::Sunken)
         {
            AddSlopedRecess((int)i, depth, floorMesh);
            continue;
         }
         const CuppedInserts::Cup& cup = cupList[i];
         // The camera ray through a playfield point P reaches the sunken floor at P + (P - eye) * depth / eye.z.
         // Over the insert that offset barely varies, so the floor seen through the opening is the outline moved by
         // the offset at its center, and the floor visible from the camera is the overlap of the two outlines.
         const Vertex2D eye2(m_eye.x, m_eye.y);
         const float k = depth / m_eye.z;
         const Vertex2D shift = (cup.center - eye2) * k;
         vector<Vertex2D> floorSeen = cup.outline; // the opening, moved back onto the floor
         for (Vertex2D& p : floorSeen)
            p = p - shift;
         const vector<Vertex2D> floorPoly = ClipConvex(cup.outline, floorSeen);
         if (floorPoly.size() >= 3)
         {
            // Fan around the centroid, each point textured with the artwork where its ray meets the floor
            const unsigned int base = (unsigned int)floorMesh.m_vertices.size();
            Vertex2D c(0.f, 0.f);
            for (const Vertex2D& p : floorPoly)
               c = c + p;
            c = c * (1.f / (float)floorPoly.size());
            const auto addFloorVertex = [&](const Vertex2D& p)
            {
               const Vertex2D uv = PlayfieldUV(p + (p - eye2) * k);
               Vertex3D_NoTex2 v = MakeVertex(p.x, p.y, RecessLift, 0.f, 0.f, 1.f);
               v.tu = uv.x;
               v.tv = uv.y;
               floorMesh.m_vertices.push_back(v);
            };
            addFloorVertex(c);
            for (const Vertex2D& p : floorPoly)
               addFloorVertex(p);
            const unsigned int n = (unsigned int)floorPoly.size();
            for (unsigned int j = 0; j < n; j++)
               for (const unsigned int idx : { base, base + 1 + j, base + 1 + (j + 1) % n, base, base + 1 + (j + 1) % n, base + 1 + j })
                  floorMesh.m_indices.push_back(idx); // both windings: orientation depends on the outline's
         }

         // The visible wall: from each outline point back to where the floor's edge appears, on the far side only
         // (on the near side the floor edge lies outside the opening and the wall faces away from the camera).
         // Normals lean from up (lip, catching the light) to horizontal (bottom, in shadow).
         const vector<Vertex2D> normals = InwardNormals(cup.outline);
         const unsigned int base = (unsigned int)wallMesh.m_vertices.size(), n = (unsigned int)cup.outline.size();
         for (unsigned int j = 0; j < n; j++)
         {
            const Vertex2D& p = cup.outline[j];
            Vertex2D q = p - shift;
            if (!m_cups.Contains((int)i, q.x, q.y))
               q = p;
            const Vertex2D& nin = normals[j];
            wallMesh.m_vertices.push_back(MakeVertex(p.x, p.y, RecessLift, nin.x * 0.45f, nin.y * 0.45f, 0.89f));
            wallMesh.m_vertices.push_back(MakeVertex(q.x, q.y, RecessLift, nin.x * 0.98f, nin.y * 0.98f, 0.2f));
         }
         for (unsigned int j = 0; j < n; j++)
         {
            const unsigned int t0 = base + 2 * j, b0 = t0 + 1, t1 = base + 2 * ((j + 1) % n), b1 = t1 + 1;
            for (const unsigned int idx : { t0, b0, t1, t1, b0, b1, t0, t1, b0, t1, b1, b0 })
               wallMesh.m_indices.push_back(idx);
         }
      }
   SetMesh(m_recessFloor, std::move(floorMesh), live);
   SetMesh(m_recessWall, std::move(wallMesh), live);
}

void CuppedInsertsVisual::AddSlopedRecess(const int cupIndex, const float depth, Mesh& mesh) const
{
   constexpr int Rings = 8;
   const CuppedInserts::Cup& cup = m_cups.GetCups()[cupIndex];
   const Vertex2D eye2(m_eye.x, m_eye.y);
   const auto height = [&](const Vertex2D& p) { return m_cups.SurfaceHeight(cupIndex, p, depth); };
   const auto addVertex = [&](const Vertex2D& q)
   {
      // Where the camera ray through q (on the playfield plane) meets the sloped surface below it: the ray reaches
      // height h at q + (q - eye) * (-h / eye.z), and h depends on where that is, so iterate (the slopes are gentle)
      Vertex2D hit = q;
      for (int it = 0; it < 6; it++)
         hit = q + (q - eye2) * (-height(hit) / m_eye.z);
      constexpr float e = 0.5f;
      const float hx = (height(Vertex2D(hit.x + e, hit.y)) - height(Vertex2D(hit.x - e, hit.y))) / (2.f * e);
      const float hy = (height(Vertex2D(hit.x, hit.y + e)) - height(Vertex2D(hit.x, hit.y - e))) / (2.f * e);
      const float invLen = 1.f / sqrtf(hx * hx + hy * hy + 1.f);
      const Vertex2D uv = PlayfieldUV(hit);
      Vertex3D_NoTex2 v = MakeVertex(q.x, q.y, RecessLift, -hx * invLen, -hy * invLen, invLen);
      v.tu = uv.x;
      v.tv = uv.y;
      mesh.m_vertices.push_back(v);
   };

   // Center, then Rings rings scaled from the outline toward the center (the outline is convex, so each outline point
   // lies on the ray from the center in its direction and the ring index is the profile's normalized distance)
   const unsigned int base = (unsigned int)mesh.m_vertices.size(), n = (unsigned int)cup.outline.size();
   addVertex(cup.center);
   for (int k = 1; k <= Rings; k++)
      for (const Vertex2D& p : cup.outline)
         addVertex(cup.center + (p - cup.center) * ((float)k / (float)Rings));
   const auto ringVertex = [&](const int k, const unsigned int j) { return base + 1 + (unsigned int)(k - 1) * n + j % n; };
   const auto addTriangle = [&](const unsigned int a, const unsigned int b, const unsigned int c)
   {
      for (const unsigned int idx : { a, b, c, a, c, b }) // both windings: orientation depends on the outline's
         mesh.m_indices.push_back(idx);
   };
   for (unsigned int j = 0; j < n; j++)
      addTriangle(base, ringVertex(1, j), ringVertex(1, j + 1));
   for (int k = 1; k < Rings; k++)
      for (unsigned int j = 0; j < n; j++)
      {
         addTriangle(ringVertex(k, j), ringVertex(k + 1, j), ringVertex(k + 1, j + 1));
         addTriangle(ringVertex(k, j), ringVertex(k + 1, j + 1), ringVertex(k, j + 1));
      }
}

CuppedInsertsVisual::~CuppedInsertsVisual() { assert(m_released); }

Primitive* CuppedInsertsVisual::CreatePart(const wstring& name, const string& material, const bool transparent)
{
   Primitive* const part = static_cast<Primitive*>(EditableRegistry::CreateAndInit(ItemTypeEnum::eItemPrimitive, m_table, 0.f, 0.f));
   if (part == nullptr)
      return nullptr;
   part->SetName(m_table->GetUniqueName(name));
   part->m_desktopBackdrop = false;
   part->m_d.m_use3DMesh = true;
   part->m_d.m_staticRendering = false;
   part->m_d.m_reflectionEnabled = false;
   part->m_d.m_collidable = false;
   part->m_d.m_toy = true;
   part->m_d.m_visible = false;
   part->m_d.m_szMaterial = material;
   part->m_d.m_vPosition.Set(0.f, 0.f, 0.f);
   part->m_d.m_vSize.Set(1.f, 1.f, 1.f);
   part->m_d.m_useDepthMask = !transparent; // transparent rings blend over what is below them without hiding each other
   m_table->AddPart(part);
   part->Release(); // the table holds the part now
   return part;
}

void CuppedInsertsVisual::BuildMeshes(const vector<bool>& active, const bool live)
{
   m_builtActive = active;
   m_builtSize = m_cups.GetSize();
   const vector<CuppedInserts::Cup>& cupList = m_cups.GetCups();

   // Rim wall around every cup that dips: from the playfield surface (z 0) down one unit, scaled to the visual depth.
   // Both windings, since which side faces the camera depends on where the insert is.
   Mesh rim;
   for (size_t i = 0; i < cupList.size(); i++)
   {
      if (!active[i] || !m_cupVisuals[i].CanDip())
         continue;
      const vector<Vertex2D>& outline = cupList[i].outline;
      const vector<Vertex2D> normals = InwardNormals(outline);
      const unsigned int base = (unsigned int)rim.m_vertices.size(), n = (unsigned int)outline.size();
      for (unsigned int k = 0; k < n; k++)
      {
         rim.m_vertices.push_back(MakeVertex(outline[k].x, outline[k].y, 0.f, normals[k].x, normals[k].y, 0.f));
         rim.m_vertices.push_back(MakeVertex(outline[k].x, outline[k].y, -1.f, normals[k].x, normals[k].y, 0.f));
      }
      for (unsigned int k = 0; k < n; k++)
      {
         const unsigned int t0 = base + 2 * k, b0 = t0 + 1, t1 = base + 2 * ((k + 1) % n), b1 = t1 + 1;
         for (const unsigned int idx : { t0, b0, t1, t1, b0, b1, t0, t1, b0, t1, b1, b0 })
            rim.m_indices.push_back(idx);
      }
   }
   SetMesh(m_rim, std::move(rim), live);

   // Wear rings: WearBands bands of increasing width from the outline inward, overlapping so the edge is darkest.
   // Dipping cups get theirs at the top of their insert parts (they move down with them), flat cups on the playfield.
   for (int g = 0; g < 2; g++)
      for (int band = 0; band < WearBands; band++)
      {
         Mesh wear;
         for (size_t i = 0; i < cupList.size(); i++)
         {
            if (!active[i] || m_cupVisuals[i].CanDip() != (g == Dip))
               continue;
            const CuppedInserts::Cup& cup = cupList[i];
            const vector<Vertex2D> normals = InwardNormals(cup.outline);
            const float width = min(MMTOVPU(3.f), 0.25f * min(cup.bounds.right - cup.bounds.left, cup.bounds.bottom - cup.bounds.top)) * (float)(band + 1) / (float)WearBands;
            const float z = g == Dip ? m_cupVisuals[i].top : 0.f;
            const unsigned int base = (unsigned int)wear.m_vertices.size(), n = (unsigned int)cup.outline.size();
            for (unsigned int k = 0; k < n; k++)
            {
               const Vertex2D& p = cup.outline[k];
               const Vertex2D q = p + normals[k] * width;
               wear.m_vertices.push_back(MakeVertex(p.x, p.y, z, 0.f, 0.f, 1.f));
               wear.m_vertices.push_back(MakeVertex(q.x, q.y, z, 0.f, 0.f, 1.f));
            }
            // One winding only: transparent parts are drawn without face culling, a second winding would double the darkening
            for (unsigned int k = 0; k < n; k++)
            {
               const unsigned int o0 = base + 2 * k, i0 = o0 + 1, o1 = base + 2 * ((k + 1) % n), i1 = o1 + 1;
               for (const unsigned int idx : { o0, i0, o1, o1, i0, i1 })
                  wear.m_indices.push_back(idx);
            }
         }
         SetMesh(m_wear[g][band], std::move(wear), live);
      }
}

void CuppedInsertsVisual::SetMesh(Layer& layer, Mesh&& mesh, const bool live)
{
   if (layer.part == nullptr)
      return;
   layer.hasGeometry = !mesh.m_indices.empty();
   if (!layer.hasGeometry)
   {
      // A part needs some geometry to set up its buffers: give it a degenerate triangle and keep it hidden
      mesh.m_vertices.assign(3, MakeVertex(0.f, 0.f, 0.f, 0.f, 0.f, 1.f));
      mesh.m_indices = { 0, 1, 2 };
   }
   mesh.m_validBounds = false;
   if (!live)
   {
      layer.part->m_mesh = std::move(mesh);
      return;
   }
   // The part is being rendered: swap the mesh and rebuild its buffers between frames
   Primitive* const part = layer.part;
   auto newMesh = std::make_shared<Mesh>(std::move(mesh));
   g_pplayer->m_renderer->m_renderDevice->AddEndOfFrameCmd(
      [part, newMesh, alive = m_alive]()
      {
         if (!*alive)
            return;
         part->RenderRelease();
         part->m_mesh = std::move(*newMesh);
         part->RenderSetup(g_pplayer->m_renderer.get());
      });
}

void CuppedInsertsVisual::Update()
{
   if (m_released)
      return;
   const CuppedInserts::Look look = m_cups.GetLook();
   const bool showDip = look == CuppedInserts::Look::Dip || look == CuppedInserts::Look::DipAndShading;
   const bool showWear = look == CuppedInserts::Look::Shading || look == CuppedInserts::Look::DipAndShading;
   const float depth = m_cups.GetVisualDepth();
   const float dipDepth = showDip ? depth : 0.f;
   // 3D insert parts are moved down as a whole, which only matches the Sunken profile
   const float partDipDepth = m_cups.GetProfile() == CuppedInserts::Profile::Sunken ? dipDepth : 0.f;

   const vector<bool> active = GetActive();
   if (active != m_builtActive || m_cups.GetSize() != m_builtSize)
      BuildMeshes(active, true);

   // The recess overlay of painted inserts depends on the depth, the profile and the camera too
   if (m_hasEye
      && (active != m_recessActive || dipDepth != m_recessDepth || m_cups.GetSize() != m_recessSize || m_cups.GetProfile() != m_recessProfile
         || (m_eye - m_recessEye).Length() > RecessEyeTolerance))
      BuildRecess(active, dipDepth, true);
   for (Layer* const layer : { &m_recessFloor, &m_recessWall })
      if (layer->part)
         layer->part->m_d.m_visible = layer->hasGeometry && dipDepth > 0.f;

   // Lower the insert parts of the cups that dip
   bool changed = partDipDepth != m_appliedDipDepth;
   for (size_t i = 0; i < m_cupVisuals.size(); i++)
   {
      const bool dip = active[i] && m_cupVisuals[i].CanDip() && partDipDepth > 0.f;
      changed |= dip != m_appliedDip[i];
      m_appliedDip[i] = dip;
      for (const InsertPart& p : m_cupVisuals[i].parts)
         p.part->m_d.m_vPosition.z = p.z - (dip ? partDipDepth : 0.f);
   }
   m_appliedDipDepth = partDipDepth;
   // Parts drawn in the static prepass only move once the prepass is drawn again
   if (changed && m_hasStaticInsertParts && g_pplayer && g_pplayer->m_renderer)
   {
      g_pplayer->m_renderer->DisableStaticPrePass(true);
      g_pplayer->m_renderer->DisableStaticPrePass(false);
   }

   if (m_rim.part)
   {
      m_rim.part->m_d.m_visible = m_rim.hasGeometry && partDipDepth > 0.f;
      m_rim.part->m_d.m_vSize.z = max(partDipDepth, 0.01f);
   }

   // Darker as the cup gets deeper: per band opacity, the three bands stack at the edge
   m_wearMaterial->m_fOpacity = clamp(0.06f + 0.1f * VPUTOMM(depth), 0.06f, 0.3f);
   for (int g = 0; g < 2; g++)
      for (Layer& layer : m_wear[g])
         if (layer.part)
         {
            layer.part->m_d.m_visible = layer.hasGeometry && showWear && depth > 0.f;
            layer.part->m_d.m_vPosition.z = WearLift - (g == Dip ? partDipDepth : 0.f);
         }
}

void CuppedInsertsVisual::Release()
{
   if (m_released)
      return;
   m_released = true;
   *m_alive = false;

   for (const CupVisual& cv : m_cupVisuals)
      for (const InsertPart& p : cv.parts)
         p.part->m_d.m_vPosition.z = p.z;

   const auto remove = [this](Layer& layer)
   {
      if (layer.part == nullptr)
         return;
      if (FindIndexOf(m_table->GetParts(), (IEditable*)layer.part) != -1)
      {
         layer.part->RenderRelease();
         m_table->RemovePart(layer.part);
      }
      layer.part = nullptr;
   };
   remove(m_rim);
   remove(m_recessFloor);
   remove(m_recessWall);
   for (auto& group : m_wear)
      for (Layer& layer : group)
         remove(layer);

   for (Material* const mat : { m_rimMaterial, m_wearMaterial })
      if (mat && FindIndexOf(m_table->GetMaterialList(), mat) != -1)
         m_table->RemoveMaterial(mat);
   m_rimMaterial = m_wearMaterial = nullptr;
   m_table->SetupLookUpTables(true);
}
