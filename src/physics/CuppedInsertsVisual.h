// license:GPLv3+

#pragma once

#include "CuppedInserts.h"

class PinTable;
class Primitive;
class Material;
class Mesh;

// Draws the cups of CuppedInserts in the 3D scene, through ordinary table parts so the renderer's own lighting,
// ambient occlusion, ball shadows and reflections treat them like any other geometry.
//
// Dip, two ways depending on how the table builds its inserts:
// - 3D inserts (separate parts seen through a hole in the playfield: its image is transparent there, or its mesh has
//   no surface there): the insert parts over a cup are moved down by the visual depth, and a wall is drawn around the
//   hole from the playfield surface down to the lowered insert.
// - Painted inserts (artwork on a solid playfield, lit from above): a recess overlay, seen from the fixed play camera.
//   Inside the outline, the floor shows the playfield artwork where the camera ray through that point would hit the
//   sunken floor (shifted away from the viewer), and the far side shows the part of the cup wall the camera can see.
//   Sloped profiles have no wall: the overlay follows the curved surface and carries its normals, so the renderer's
//   lighting shades the slopes. Built for convex outlines (circles, ovals); other shapes get the shading only.
// 3D inserts only dip with the Sunken profile (the insert parts are moved, not bent); sloped profiles get the shading.
// Shading: a dark ring fading inward from the insert edge, the grime and shadow a worn cup collects.
//
// The added parts are runtime only (never saved), each holding the geometry of every cup it draws. The 3D wall is
// built one unit deep and scaled to the visual depth, and the dipping rings move with the lowered inserts, so those
// depth changes are transform changes. The recess depends on the depth and the camera, so it is rebuilt (between
// frames) when either changes, as are all meshes when the set of active cups changes.
class CuppedInsertsVisual final
{
public:
   CuppedInsertsVisual(PinTable* const table, const CuppedInserts& cups);
   ~CuppedInsertsVisual();

   // Apply the current settings (enabled, depth, look, shape filter)
   void Update();
   // Called every frame with the camera position in playfield coordinates
   void SetEye(const Vertex3Ds& eye);
   // Restore the table's insert parts and remove the added parts and materials
   void Release();

private:
   struct InsertPart
   {
      Primitive* part;
      float z; // original position
   };
   struct CupVisual
   {
      bool hasHole = false;     // the insert is seen through a hole in the playfield
      vector<InsertPart> parts; // the table's 3D parts forming the insert
      float top = 0.f;          // highest point of those parts, where the dipping wear ring is drawn
      bool convex = false;      // the outline is convex (needed for the recess overlay)
      bool CanDip() const { return hasHole && !parts.empty(); }
   };
   // A flat triangle of the playfield mesh with its texture coordinates, to sample the artwork anywhere
   struct SurfaceTriangle
   {
      Vertex2D p[3];
      Vertex2D uv[3];
   };

   static constexpr int WearBands = 3; // overlapping transparent bands, darker toward the edge
   enum Group { Dip, Flat };

   // One runtime part and the mesh it should show
   struct Layer
   {
      Primitive* part = nullptr;
      bool hasGeometry = false;
   };

   Primitive* CreatePart(const wstring& name, const string& material, const bool transparent);
   void BuildMeshes(const vector<bool>& active, const bool live);
   void BuildRecess(const vector<bool>& active, const float depth, const bool live);
   // Recess overlay of a sloped cup (Dish, Bowl...): a polar grid over the outline, each point textured with the
   // artwork where the camera ray through it meets the sloped surface, and given that surface's normal for lighting
   void AddSlopedRecess(const int cup, const float depth, Mesh& mesh) const;
   void SetMesh(Layer& layer, Mesh&& mesh, const bool live);
   Vertex2D PlayfieldUV(const Vertex2D& p) const;
   vector<bool> GetActive() const;

   PinTable* const m_table;
   const CuppedInserts& m_cups;
   vector<CupVisual> m_cupVisuals;
   vector<SurfaceTriangle> m_playfieldSurface;
   vector<bool> m_builtActive; // the active cups the meshes were built for
   float m_builtSize = 0.f;    // and the cup size

   Material* m_rimMaterial = nullptr;
   Material* m_wearMaterial = nullptr;
   Layer m_rim;
   Layer m_wear[2][WearBands]; // [Group][band]
   Layer m_recessFloor;
   Layer m_recessWall;
   bool m_hasStaticInsertParts = false;
   float m_appliedDipDepth = 0.f; // offset currently applied to the insert parts
   vector<bool> m_appliedDip;     // cups whose insert parts are currently lowered

   // Recess state: camera, and what the recess meshes were built for
   bool m_hasEye = false;
   Vertex3Ds m_eye;
   Vertex3Ds m_recessEye;
   float m_recessDepth = 0.f;
   float m_recessSize = 0.f;
   CuppedInserts::Profile m_recessProfile = CuppedInserts::Profile::Sunken;
   vector<bool> m_recessActive;

   std::shared_ptr<bool> m_alive = std::make_shared<bool>(true); // guards mesh swaps queued to the end of a frame
   bool m_released = false;
};
