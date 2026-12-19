// license:GPLv3+

#include "core/stdafx.h"

#include "CuppedInserts.h"

#include "CuppedInsertsVisual.h"
#include "PhysicsEngine.h"
#include "imgui/imgui.h"
#include "parts/ball.h"
#include "parts/bumper.h"
#include "parts/kicker.h"
#include "parts/light.h"
#include "parts/pintable.h"

namespace
{
// Outline size accepted as an insert. Real inserts run from small round lamps to long arrows; anything bigger is
// a lighting wash (GI, backlight), anything smaller is a stray point light.
const float MinInsertSize = MMTOVPU(8.f);
const float MaxInsertSize = MMTOVPU(90.f);

bool PointInPolygon(const vector<Vertex2D>& poly, const float x, const float y)
{
   bool inside = false;
   for (size_t i = 0, j = poly.size() - 1; i < poly.size(); j = i++)
   {
      const Vertex2D& a = poly[i];
      const Vertex2D& b = poly[j];
      if (((a.y > y) != (b.y > y)) && (x < (b.x - a.x) * (y - a.y) / (b.y - a.y) + a.x))
         inside = !inside;
   }
   return inside;
}

// Closest point to p on the closed outline
Vertex2D ClosestPointOnOutline(const vector<Vertex2D>& poly, const Vertex2D& p)
{
   Vertex2D best = poly[0];
   float bestD2 = FLT_MAX;
   for (size_t i = 0, j = poly.size() - 1; i < poly.size(); j = i++)
   {
      const Vertex2D& a = poly[j];
      const Vertex2D& b = poly[i];
      const Vertex2D ab = b - a;
      const float len2 = ab.LengthSquared();
      const float t = len2 > 0.f ? clamp((p - a).Dot(ab) / len2, 0.f, 1.f) : 0.f;
      const Vertex2D c = a + ab * t;
      const float d2 = (p - c).LengthSquared();
      if (d2 < bestD2)
      {
         bestD2 = d2;
         best = c;
      }
   }
   return best;
}

float PolygonArea(const vector<Vertex2D>& poly)
{
   float area = 0.f;
   for (size_t i = 0, j = poly.size() - 1; i < poly.size(); j = i++)
      area += poly[j].x * poly[i].y - poly[i].x * poly[j].y;
   return fabsf(area) * 0.5f;
}

float DistanceToOutline(const vector<Vertex2D>& poly, const Vertex2D& p) { return (p - ClosestPointOnOutline(poly, p)).Length(); }

// Classify an outline by comparing it to the ellipse with the same area moments: a circle or an oval matches its
// ellipse everywhere, while an arrow, triangle, square or star has corners far outside it.
// MaxEllipseDeviation is the largest accepted distance of an outline point from that ellipse, as a fraction of the
// ellipse radius in that direction (a square's corners stick out by 22%, a hexagon's by about 7%).
constexpr double MaxEllipseDeviation = 0.12;
constexpr double MaxCircleAspect = 1.15; // longest over shortest axis

CuppedInserts::Shape ClassifyShape(const vector<Vertex2D>& poly, Vertex2D& centroid, string& detail)
{
   // Area, centroid and second moments of the polygon (Green's theorem; the signs cancel whatever the winding)
   double a = 0., cx = 0., cy = 0., ixx = 0., iyy = 0., ixy = 0.;
   for (size_t i = 0, j = poly.size() - 1; i < poly.size(); j = i++)
   {
      const double x0 = poly[j].x, y0 = poly[j].y, x1 = poly[i].x, y1 = poly[i].y;
      const double cr = x0 * y1 - x1 * y0;
      a += cr;
      cx += (x0 + x1) * cr;
      cy += (y0 + y1) * cr;
      ixx += (x0 * x0 + x0 * x1 + x1 * x1) * cr;
      iyy += (y0 * y0 + y0 * y1 + y1 * y1) * cr;
      ixy += (x0 * y1 + 2. * x0 * y0 + 2. * x1 * y1 + x1 * y0) * cr;
   }
   a *= 0.5;
   if (fabs(a) < 1e-6)
   {
      centroid = poly[0];
      detail = "degenerate outline"s;
      return CuppedInserts::Shape::Other;
   }
   cx /= 6. * a;
   cy /= 6. * a;
   centroid = Vertex2D((float)cx, (float)cy);
   const double mxx = ixx / (12. * a) - cx * cx, myy = iyy / (12. * a) - cy * cy, mxy = ixy / (24. * a) - cx * cy;

   // Principal axes. A uniform ellipse with semi-axes ra, rb has variance ra²/4 and rb²/4 along them.
   const double halfTrace = 0.5 * (mxx + myy);
   const double disc = sqrt(max(0., halfTrace * halfTrace - (mxx * myy - mxy * mxy)));
   const double ra = 2. * sqrt(max(0., halfTrace + disc)), rb = 2. * sqrt(max(0., halfTrace - disc));
   if (rb < 1e-6)
   {
      detail = "degenerate outline"s;
      return CuppedInserts::Shape::Other;
   }
   const double angle = 0.5 * atan2(2. * mxy, mxx - myy);
   const double c = cos(angle), s = sin(angle);
   double deviation = 0.;
   for (const Vertex2D& p : poly)
   {
      const double dx = p.x - cx, dy = p.y - cy;
      const double u = (dx * c + dy * s) / ra, v = (dy * c - dx * s) / rb;
      deviation = max(deviation, fabs(sqrt(u * u + v * v) - 1.));
   }
   const double aspect = ra / rb;
   detail = std::format("aspect {:.2f}, off ellipse by {:.0f}%", aspect, deviation * 100.);
   if (deviation > MaxEllipseDeviation)
      return CuppedInserts::Shape::Other;
   return aspect <= MaxCircleAspect ? CuppedInserts::Shape::Circle : CuppedInserts::Shape::Oval;
}
}

const VPX::Properties::PropertyRegistry::PropId CuppedInserts::SizePropId = Settings::GetRegistry().Register(std::make_unique<VPX::Properties::FloatPropertyDef>("Player"s,
   "CuppedInsertsSize"s, "Cupped Insert Size"s,
   "Size of the cups as a percentage of the insert lights' outline. Tables often draw a light bigger than the insert artwork; lower it until the outlines (Show Cupped Inserts) sit on the painted insert edge"s,
   false, CuppedInserts::MinSize * 100.f, 100.f, 1.f, 100.f));

const VPX::Properties::PropertyRegistry::PropId CuppedInserts::ProfilePropId = Settings::GetRegistry().Register(std::make_unique<VPX::Properties::EnumPropertyDef>("Player"s,
   "CuppedInsertsProfile"s, "Cupped Insert Profile"s,
   "Cross section of the cups. Dish, Bowl, Cone and Worn edge are deepest at the center (the depth setting) and slope up to the edge; Sunken drops the whole insert with a sharp step at the edge"s,
   false, 0, 0, vector<string> { "Dish (smooth)"s, "Bowl"s, "Cone"s, "Worn edge"s, "Sunken"s }));

CuppedInserts::CuppedInserts() = default;
CuppedInserts::~CuppedInserts() = default;

float CuppedInserts::ProfileDepth(const Profile profile, const float t)
{
   const float x = clamp(t, 0.f, 1.f);
   switch (profile)
   {
   case Profile::Dish:
   {
      // (1 - t²)²: level at the center and at the edge, so the surface meets the playfield without any crease
      const float u = 1.f - x * x;
      return u * u;
   }
   case Profile::Bowl: return 1.f - x * x;
   case Profile::Cone: return 1.f - x;
   case Profile::WornEdge:
   {
      // Flat over the inner half, then a smoothstep up to the edge
      if (x <= 0.5f)
         return 1.f;
      const float u = (x - 0.5f) * 2.f;
      return 1.f - u * u * (3.f - 2.f * u);
   }
   default: return x < 1.f ? 1.f : 0.f;
   }
}

void CuppedInserts::SetProfile(const Profile profile)
{
   m_profile = profile;
   UpdateVisuals();
}

float CuppedInserts::RadiusAlong(const int cup, const Vertex2D& dir) const
{
   // Nearest crossing of the ray from the center with the outline
   const Cup& c = m_cups[cup];
   float best = FLT_MAX;
   for (size_t i = 0, j = c.outline.size() - 1; i < c.outline.size(); j = i++)
   {
      const Vertex2D& a = c.outline[j];
      const Vertex2D e = c.outline[i] - a;
      const float denom = dir.x * e.y - dir.y * e.x;
      if (fabsf(denom) < 1e-9f)
         continue;
      const Vertex2D w = a - c.center;
      const float s = (w.x * e.y - w.y * e.x) / denom;
      const float u = (w.x * dir.y - w.y * dir.x) / denom;
      if (u >= 0.f && u <= 1.f && s > 1e-4f)
         best = min(best, s);
   }
   return best == FLT_MAX ? 0.f : best;
}

float CuppedInserts::SurfaceHeight(const int cup, const Vertex2D& p, const float depth) const
{
   const Vertex2D v = p - m_cups[cup].center;
   const float rho = v.Length();
   if (rho < 1e-4f)
      return -depth * ProfileDepth(m_profile, 0.f);
   const float r = RadiusAlong(cup, v * (1.f / rho));
   if (r <= 0.f || rho >= r)
      return 0.f;
   return -depth * ProfileDepth(m_profile, rho / r);
}

const char* CuppedInserts::ShapeName(const Shape shape)
{
   switch (shape)
   {
   case Shape::Circle: return "circle";
   case Shape::Oval: return "oval";
   default: return "other shape";
   }
}

void CuppedInserts::SetEnabled(const bool enabled)
{
   m_enabled = enabled;
   if (enabled)
      m_engaged = true;
   UpdateVisuals();
}

void CuppedInserts::SetDepth(const float depthVPU)
{
   m_depth = clamp(depthVPU, 0.f, MMTOVPU(MaxDepthMM));
   UpdateVisuals();
}

void CuppedInserts::SetShapeFilter(const ShapeFilter filter)
{
   m_shapeFilter = filter;
   UpdateActive();
   UpdateVisuals();
}

void CuppedInserts::SetLook(const Look look)
{
   m_look = look;
   UpdateVisuals();
}

void CuppedInserts::SetSize(const float fraction)
{
   // Cups only shrink inside their full outline, so the lookup grid and the colliders' bounds (built from the full
   // outlines) stay valid, and the outline vectors keep their size: the physics thread reads them while this runs.
   m_size = clamp(fraction, MinSize, 1.f);
   for (Cup& cup : m_cups)
   {
      FRect b(FLT_MAX, -FLT_MAX, FLT_MAX, -FLT_MAX);
      for (size_t i = 0; i < cup.outline.size(); i++)
      {
         const Vertex2D p = cup.center + (cup.fullOutline[i] - cup.center) * m_size;
         cup.outline[i] = p;
         b.left = min(b.left, p.x);
         b.right = max(b.right, p.x);
         b.top = min(b.top, p.y);
         b.bottom = max(b.bottom, p.y);
      }
      cup.bounds = b;
   }
   UpdateVisuals();
}

void CuppedInserts::SetVisualScale(const float scale)
{
   m_visualScale = max(scale, 1.f);
   UpdateVisuals();
}

void CuppedInserts::UpdateActive()
{
   m_active.resize(m_cups.size());
   for (size_t i = 0; i < m_cups.size(); i++)
   {
      const Shape shape = m_cups[i].shape;
      m_active[i] = m_shapeFilter == ShapeFilter::All || shape == Shape::Circle || (m_shapeFilter == ShapeFilter::CirclesAndOvals && shape == Shape::Oval);
   }
}

int CuppedInserts::GetActiveCount() const { return (int)std::count(m_active.begin(), m_active.end(), true); }

void CuppedInserts::UpdateVisuals()
{
   if (m_visual)
      m_visual->Update();
}

void CuppedInserts::SetupVisuals(PinTable* const table)
{
   m_visual = std::make_unique<CuppedInsertsVisual>(table, *this);
   m_visual->Update();
}

void CuppedInserts::OnFrame(const Vertex3Ds& eye)
{
   if (m_visual)
      m_visual->SetEye(eye);
}

void CuppedInserts::ReleaseVisuals()
{
   if (m_visual)
      m_visual->Release();
   m_visual = nullptr;
}

void CuppedInserts::DrawMarkers(const std::function<Vertex2D(const Vertex3Ds&)>& project, ImDrawList* const drawList) const
{
   if (!m_showMarkers || !m_enabled)
      return;
   const ImU32 color = IM_COL32(0, 255, 0, 255);
   vector<ImVec2> points;
   for (size_t i = 0; i < m_cups.size(); i++)
   {
      if (!m_active[i])
         continue;
      points.clear();
      for (const Vertex2D& p : m_cups[i].outline)
      {
         const Vertex2D s = project(Vertex3Ds(p.x, p.y, 0.f));
         if (s.x == FLT_MAX)
            break;
         points.emplace_back(s.x, s.y);
      }
      if (points.size() == m_cups[i].outline.size())
         drawList->AddPolyline(points.data(), (int)points.size(), color, ImDrawFlags_Closed, 3.f);
   }
}

void CuppedInserts::Build(PinTable* const table, PhysicsEngine* const physics, const HitObject& playfieldMaterial, vector<HitObject*>& colliders)
{
   m_cups.clear();

   // A sunken floor must not cover a kicker hole (it would close it) or a bumper skirt (it would change how it plays)
   struct Keepout
   {
      Vertex2D center;
      float radius;
   };
   vector<Keepout> keepouts;
   for (IEditable* const pe : table->GetParts())
   {
      if (pe->GetItemType() == eItemKicker)
         keepouts.push_back({ static_cast<Kicker*>(pe)->m_d.m_vCenter, static_cast<Kicker*>(pe)->m_d.m_radius });
      else if (pe->GetItemType() == eItemBumper)
         keepouts.push_back({ static_cast<Bumper*>(pe)->m_d.m_vCenter, static_cast<Bumper*>(pe)->m_d.m_radius });
   }

   struct Candidate
   {
      Cup cup;
      float area;
      string name;
   };
   vector<Candidate> candidates;
   int nLights = 0;
   for (IEditable* const pe : table->GetParts())
   {
      if (pe->GetItemType() != eItemLight)
         continue;
      Light* const light = static_cast<Light*>(pe);
      nLights++;
      const string name = light->GetName();
      const auto skip = [&name](const string& why) { PLOGI << "Cupped inserts: skipped light '" << name << "': " << why; };

      if (!light->m_d.m_szSurface.empty())
      {
         skip("not on the playfield (surface '" + light->m_d.m_szSurface + "')");
         continue;
      }
      if (name.size() >= 2 && (name[0] == 'g' || name[0] == 'G') && (name[1] == 'i' || name[1] == 'I'))
      {
         skip("general illumination"s);
         continue;
      }

      vector<RenderVertex> vvertex;
      light->m_curve.GetRgVertex(vvertex);
      if (vvertex.size() < 3)
      {
         skip("no outline"s);
         continue;
      }

      Cup cup;
      cup.source = light;
      cup.outline.reserve(vvertex.size());
      cup.bounds = FRect(FLT_MAX, -FLT_MAX, FLT_MAX, -FLT_MAX);
      for (const RenderVertex& v : vvertex)
      {
         cup.outline.emplace_back(v.x, v.y);
         cup.bounds.left = min(cup.bounds.left, v.x);
         cup.bounds.right = max(cup.bounds.right, v.x);
         cup.bounds.top = min(cup.bounds.top, v.y);
         cup.bounds.bottom = max(cup.bounds.bottom, v.y);
      }

      const float w = cup.bounds.right - cup.bounds.left, h = cup.bounds.bottom - cup.bounds.top;
      if (max(w, h) > MaxInsertSize || min(w, h) < MinInsertSize)
      {
         skip(std::format("outline {:.0f}x{:.0f} is not insert sized", w, h));
         continue;
      }
      if (cup.bounds.right < table->m_left || cup.bounds.left > table->m_right || cup.bounds.bottom < table->m_top || cup.bounds.top > table->m_bottom)
      {
         skip("outside the playfield"s);
         continue;
      }
      bool blocked = false;
      for (const Keepout& k : keepouts)
         if (PointInPolygon(cup.outline, k.center.x, k.center.y) || DistanceToOutline(cup.outline, k.center) < k.radius)
         {
            blocked = true;
            break;
         }
      if (blocked)
      {
         skip("overlaps a kicker or bumper"s);
         continue;
      }

      cup.name = name;
      const float area = PolygonArea(cup.outline);
      candidates.push_back({ std::move(cup), area, name });
   }

   // Several lights often share one insert (the lamp plus bloom or reflection copies). Keep the largest outline and
   // drop any whose center falls inside an outline already kept, so no rim ends up inside another cup.
   std::ranges::sort(candidates, [](const Candidate& a, const Candidate& b) { return a.area > b.area; });
   for (Candidate& c : candidates)
   {
      const float cx = (c.cup.bounds.left + c.cup.bounds.right) * 0.5f, cy = (c.cup.bounds.top + c.cup.bounds.bottom) * 0.5f;
      bool duplicate = false;
      for (const Cup& kept : m_cups)
         if (PointInPolygon(kept.outline, cx, cy))
         {
            duplicate = true;
            break;
         }
      if (duplicate)
      {
         PLOGI << "Cupped inserts: skipped light '" << c.name << "': shares an insert with a larger outline";
         continue;
      }
      string shapeDetail;
      c.cup.shape = ClassifyShape(c.cup.outline, c.cup.center, shapeDetail);
      c.cup.fullOutline = c.cup.outline;
      c.cup.fullBounds = c.cup.bounds;
      PLOGI << "Cupped inserts: insert '" << c.name << "' at (" << (int)cx << ", " << (int)cy << ") size "
            << (int)(c.cup.bounds.right - c.cup.bounds.left) << 'x' << (int)(c.cup.bounds.bottom - c.cup.bounds.top) << ", " << ShapeName(c.cup.shape) << " ("
            << shapeDetail << ')';
      m_cups.push_back(std::move(c.cup));
   }
   int nByShape[3] {};
   for (const Cup& cup : m_cups)
      nByShape[(int)cup.shape]++;
   PLOGI << "Cupped inserts: " << m_cups.size() << " inserts found among " << nLights << " lights: " << nByShape[0] << " circles, " << nByShape[1] << " ovals, "
         << nByShape[2] << " other shapes";

   m_cupState.assign(m_cups.size(), CupState());
   UpdateActive();
   BuildGrid();

   for (int i = 0; i < (int)m_cups.size(); i++)
      for (const bool isRim : { false, true })
      {
         HitCuppedInsert* const hit = new HitCuppedInsert(m_cups[i].source, *this, i, isRim);
         hit->m_elasticity = playfieldMaterial.m_elasticity;
         hit->m_elasticityFalloff = playfieldMaterial.m_elasticityFalloff;
         hit->m_friction = playfieldMaterial.m_friction;
         hit->m_scatter = playfieldMaterial.m_scatter;
         hit->SetPhysics(physics);
         hit->CalcHitBBox();
         colliders.push_back(hit); // owned by the physics engine, which adds them to its static quadtree
      }
}

void CuppedInserts::BuildGrid()
{
   m_grid.clear();
   m_gridW = m_gridH = 0;
   if (m_cups.empty())
      return;
   FRect extent(FLT_MAX, -FLT_MAX, FLT_MAX, -FLT_MAX);
   for (const Cup& cup : m_cups)
   {
      extent.left = min(extent.left, cup.fullBounds.left);
      extent.right = max(extent.right, cup.fullBounds.right);
      extent.top = min(extent.top, cup.fullBounds.top);
      extent.bottom = max(extent.bottom, cup.fullBounds.bottom);
   }
   m_gridX0 = extent.left;
   m_gridY0 = extent.top;
   m_gridW = (int)((extent.right - extent.left) / GridCellSize) + 1;
   m_gridH = (int)((extent.bottom - extent.top) / GridCellSize) + 1;
   m_grid.resize((size_t)m_gridW * m_gridH);
   for (int i = 0; i < (int)m_cups.size(); i++)
   {
      const FRect& b = m_cups[i].fullBounds;
      const int x0 = (int)((b.left - m_gridX0) / GridCellSize), x1 = (int)((b.right - m_gridX0) / GridCellSize);
      const int y0 = (int)((b.top - m_gridY0) / GridCellSize), y1 = (int)((b.bottom - m_gridY0) / GridCellSize);
      for (int y = y0; y <= y1; y++)
         for (int x = x0; x <= x1; x++)
            m_grid[(size_t)y * m_gridW + x].push_back(i);
   }
}

bool CuppedInserts::Contains(const int cup, const float x, const float y) const
{
   const Cup& c = m_cups[cup];
   return x >= c.bounds.left && x <= c.bounds.right && y >= c.bounds.top && y <= c.bounds.bottom && PointInPolygon(c.outline, x, y);
}

void CuppedInserts::StepOneMillisecond(const vector<Ball *> &balls)
{
   if (!m_engaged || m_cups.empty())
      return;
   for (CupState &s : m_cupState)
      s.occupied = false;
   for (const Ball *const ball : balls)
   {
      const BallS &b = ball->m_hitBall.m_d;
      if (b.m_lockedInKicker)
         continue;
      const int cup = FindCup(b.m_pos.x, b.m_pos.y);
      if (cup < 0)
         continue;
      CupState &s = m_cupState[cup];
      s.occupied = true;
      // A ball below the deepest floor any depth setting allows has broken through the cup: this should never happen,
      // so make it visible. (Compared to the deepest floor rather than the current one, since flattening a cup or
      // lowering the depth live leaves a resting ball briefly below the new floor.)
      if (b.m_pos.z < b.m_radius - MMTOVPU(MaxDepthMM) - 1.f && b.m_pos.z > -b.m_radius && !s.warnedBelow)
      {
         s.warnedBelow = true;
         PLOGW << "Cupped inserts: ball below the floor of insert '" << m_cups[cup].name << "' at z=" << b.m_pos.z;
      }
      if (b.m_vel.LengthSquared() >= RestSpeed * RestSpeed)
         s.restMs = 0.f;
      else if ((s.restMs += 1.f) > RestTimeMs && !s.relaxed)
      {
         s.relaxed = true;
         PLOGI << "Cupped inserts: freed a ball resting in insert '" << m_cups[cup].name << '\'';
      }
   }
   for (CupState &s : m_cupState)
      if (!s.occupied)
      {
         s.restMs = 0.f;
         s.relaxed = false;
      }
}

int CuppedInserts::FindCup(const float x, const float y) const
{
   const int gx = (int)floorf((x - m_gridX0) / GridCellSize), gy = (int)floorf((y - m_gridY0) / GridCellSize);
   if (gx < 0 || gy < 0 || gx >= m_gridW || gy >= m_gridH)
      return -1;
   for (const int i : m_grid[(size_t)gy * m_gridW + gx])
      if (m_active[i] && Contains(i, x, y))
         return i;
   return -1;
}


HitCuppedInsert::HitCuppedInsert(IEditable* const editable, const CuppedInserts& owner, const int cup, const bool isRim)
   : HitObject(editable)
   , m_owner(owner)
   , m_cup(cup)
   , m_isRim(isRim)
{
}

void HitCuppedInsert::CalcHitBBox()
{
   // Cover the largest and deepest cup the settings allow, since size and depth can be changed live
   const FRect& b = m_owner.GetCups()[m_cup].fullBounds;
   m_hitBBox = FRect3D(b.left, b.right, b.top, b.bottom, -MMTOVPU(CuppedInserts::MaxDepthMM) - 1.f, 100.f);
}

bool HitCuppedInsert::Evaluate(const Vertex3Ds& pos, const float radius, float& dist, Vertex3Ds& normal) const
{
   if (!m_isRim)
   {
      const float depth = m_owner.GetEffectiveDepth(m_cup);
      if (m_owner.GetProfile() != CuppedInserts::Profile::Sunken && depth > 0.f)
      {
         EvaluateSlopedFloor(pos, radius, depth, dist, normal);
         return true;
      }
      // Sunken floor
      dist = pos.z - radius + depth;
      normal = Vertex3Ds(0.f, 0.f, 1.f);
      return true;
   }

   // Rim: the outline edge at playfield height. Touching it pushes the ball away from the edge and upward.
   if (pos.z <= 0.f)
      return false;
   const Vertex2D q = ClosestPointOnOutline(m_owner.GetCups()[m_cup].outline, Vertex2D(pos.x, pos.y));
   const Vertex3Ds toBall(pos.x - q.x, pos.y - q.y, pos.z);
   const float len = toBall.Length();
   dist = len - radius;
   normal = toBall * (1.f / len); // len >= pos.z > 0
   return true;
}

void HitCuppedInsert::EvaluateSlopedFloor(const Vertex3Ds& pos, const float radius, const float depth, float& dist, Vertex3Ds& normal) const
{
   // A ball set down at the center's xy rests at the height max over surface points P of h(P) + sqrt(r² - |P - c|²),
   // touching the surface at the point that gives the maximum. For a cup symmetric about its center, that point lies on
   // the line from the cup center through the ball center (at any distance s from the center, the nearest surface point
   // is on that line), so the search is one dimensional. For ovals it is a close approximation.
   const CuppedInserts::Cup& cup = m_owner.GetCups()[m_cup];
   const Vertex2D v(pos.x - cup.center.x, pos.y - cup.center.y);
   const float rc = v.Length();
   const Vertex2D dir = rc > 1e-4f ? v * (1.f / rc) : Vertex2D(1.f, 0.f);
   const float edge = m_owner.RadiusAlong(m_cup, dir);
   const float s0 = max(0.f, rc - radius), s1 = min(edge, rc + radius);
   if (edge <= 0.f || s1 <= s0)
   {
      dist = pos.z - radius;
      normal = Vertex3Ds(0.f, 0.f, 1.f);
      return;
   }
   const CuppedInserts::Profile profile = m_owner.GetProfile();
   const float r2 = radius * radius;
   const auto height = [&](const float s) { return -depth * CuppedInserts::ProfileDepth(profile, s / edge); };
   const auto restHeight = [&](const float s)
   {
      const float d = s - rc;
      return height(s) + sqrtf(max(0.f, r2 - d * d));
   };

   // Coarse scan, then golden section search around the best sample
   constexpr int Samples = 24;
   const float step = (s1 - s0) / (float)Samples;
   int bestI = 0;
   float bestG = -FLT_MAX;
   for (int i = 0; i <= Samples; i++)
   {
      const float g = restHeight(s0 + step * (float)i);
      if (g > bestG)
      {
         bestG = g;
         bestI = i;
      }
   }
   float a = s0 + step * (float)max(bestI - 1, 0), b = s0 + step * (float)min(bestI + 1, Samples);
   constexpr float invPhi = 0.618034f;
   float x1 = b - (b - a) * invPhi, x2 = a + (b - a) * invPhi;
   float g1 = restHeight(x1), g2 = restHeight(x2);
   for (int i = 0; i < 20; i++)
   {
      if (g1 < g2)
      {
         a = x1;
         x1 = x2;
         g1 = g2;
         x2 = a + (b - a) * invPhi;
         g2 = restHeight(x2);
      }
      else
      {
         b = x2;
         x2 = x1;
         g2 = g1;
         x1 = b - (b - a) * invPhi;
         g1 = restHeight(x1);
      }
   }
   const float s = (a + b) * 0.5f;

   const Vertex3Ds contact(cup.center.x + dir.x * s, cup.center.y + dir.y * s, height(s));
   const Vertex3Ds toBall = pos - contact;
   const float len = toBall.Length();
   dist = len - radius;
   normal = len > 1e-6f ? toBall * (1.f / len) : Vertex3Ds(0.f, 0.f, 1.f);
}

// Mirrors HitPlane::HitTest, with the floor/rim normal in place of the playfield's fixed one
float HitCuppedInsert::HitTest(const BallS& ball, const float dtime, CollisionEvent& coll) const
{
   // A ball centered below the playfield surface is not in the cup (it rests at least radius - depth above it):
   // it is passing underneath, e.g. through a subway, and must be left alone
   if (!m_enabled || !m_owner.IsEngaged() || !m_owner.IsActive(m_cup) || ball.m_pos.z < 0.f || !m_owner.Contains(m_cup, ball.m_pos.x, ball.m_pos.y))
      return -1.0f;

   float bnd; // distance from obstacle to ball surface
   Vertex3Ds normal;
   if (!Evaluate(ball.m_pos, ball.m_radius, bnd, normal))
      return -1.0f;
   const float bnv = normal.Dot(ball.m_vel); // speed in normal direction

   if (bnv > C_CONTACTVEL) // clearly receding
      return -1.0f;

   if (bnd < ball.m_radius * -2.0f) // excessive penetration, same guard as the playfield plane
      return -1.0f;

   if (fabsf(bnv) <= C_CONTACTVEL)
   {
      // Unlike the flat playfield, also treat a slow but embedded ball as a contact: lowering the depth live leaves a
      // resting ball below the new floor, and the contact's embed correction lifts it back out instead of letting it fall.
      if (bnd <= (float)PHYS_TOUCH)
      {
         coll.m_isContact = true;
         coll.m_hitnormal = normal;
         coll.m_hit_org_normalvelocity = bnv;
         coll.m_hitdistance = bnd;
         return 0.0f;
      }
      return -1.0f;
   }

   float hittime = bnd / -bnv;
   if (hittime < 0.f)
      hittime = 0.0f; // already penetrating, collide immediately

   if (infNaN(hittime) || hittime > dtime)
      return -1.0f;

   coll.m_hitnormal = normal;
   coll.m_hitdistance = bnd;
   return hittime;
}

void HitCuppedInsert::Collide(const CollisionEvent& coll)
{
   HitBall* const ball = coll.m_ball;
   const Vertex3Ds velBefore = ball->m_d.m_vel;
   ball->Collide3DWall(coll.m_hitnormal, m_elasticity, m_elasticityFalloff, m_friction, m_scatter);

   // Push an embedded ball back out, as the playfield plane does (C_EMBEDSHOT_PLANE)
   float bnd;
   Vertex3Ds normal;
   if (Evaluate(ball->m_d.m_pos, ball->m_d.m_radius, bnd, normal) && bnd < 0.f)
      ball->m_d.m_pos -= bnd * normal;

   if (m_isRim && m_owner.m_log)
      PLOGI << "Cupped inserts: rim hit on '" << m_owner.GetCups()[m_cup].name << "' speed " << velBefore.Length() << " -> " << ball->m_d.m_vel.Length()
            << ", vertical " << velBefore.z << " -> " << ball->m_d.m_vel.z;
}

void HitCuppedInsert::DrawUI(std::function<Vertex2D(Vertex3Ds)> project, ImDrawList* drawList, bool fill) const
{
   if (!m_isRim || !m_enabled || !m_owner.IsEngaged() || !m_owner.IsActive(m_cup)) // the rim collider draws the outline for both
      return;
   const ImU32 lCol = ImGui::GetColorU32(ImGuiCol_PlotLines);
   const vector<Vertex2D>& outline = m_owner.GetCups()[m_cup].outline;
   for (size_t i = 0, j = outline.size() - 1; i < outline.size(); j = i++)
   {
      const Vertex2D p0 = project(Vertex3Ds(outline[j].x, outline[j].y, 0.f));
      const Vertex2D p1 = project(Vertex3Ds(outline[i].x, outline[i].y, 0.f));
      if (p0.x != FLT_MAX && p1.x != FLT_MAX)
         drawList->AddLine(ImVec2(p0.x, p0.y), ImVec2(p1.x, p1.y), lCol);
   }
}
