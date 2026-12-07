// license:GPLv3+

#pragma once

#include "collide.h"

class PinTable;
class PhysicsEngine;
class CuppedInsertsVisual;

// Worn ("cupped") playfield inserts.
//
// Years of ball traffic leave a real machine's plastic light inserts sitting slightly below the wood around
// them. The ball drops a little as it rolls onto one, and knocks against the rim as it rolls off.
//
// Each insert is modeled as a floor, bounded by its rim at playfield height. The floor is either sloped (deepest at
// the center and rising to the edge, see Profile) or flat and sunk by the configured depth with a sharp step at the
// rim. While the ball center is over an insert, the playfield's own surface colliders are bypassed (see DoHitTest)
// and the ball touches whichever is closer: the floor, or the rim edge. Touching the rim pushes the ball
// away from it and upward, which produces the deflection and the small hop on the way out. Fast balls skim over
// the cup, slow balls drop in and rattle, as on a real machine.
//
// Inserts are found automatically: any light lying on the playfield whose outline is insert sized. Each one is
// classified by outline shape, and only the shapes selected by the user are cupped (round inserts by default:
// those are the ones that wear into a cup on a real machine). See CuppedInsertsVisual for how a cup is drawn.
class CuppedInserts final
{
public:
   CuppedInserts();
   ~CuppedInserts();

   enum class Shape
   {
      Circle,
      Oval,
      Other, // arrows, triangles, stars, squares...
   };
   static const char* ShapeName(const Shape shape);

   // Which insert shapes get cupped (CuppedInsertsShapes setting)
   enum class ShapeFilter
   {
      Circles,
      CirclesAndOvals,
      All,
   };

   // How a cup is drawn (CuppedInsertsLook setting)
   enum class Look
   {
      Off,     // physics only
      Shading, // worn dark ring at the insert edge
      Dip,     // lowered insert and rim wall, on tables whose inserts are seen through a hole in the playfield
      DipAndShading,
   };

   // Cross section of a cup (CuppedInsertsProfile setting). The depth setting is the deepest point: the center of
   // the insert for the sloped profiles, the whole insert for Sunken.
   enum class Profile
   {
      Dish,     // smooth: flat at the center, curving up to meet the playfield with no edge at all
      Bowl,     // round bottom, rising steadily to a soft edge
      Cone,     // straight slope from the center to the edge
      WornEdge, // flat floor with a rounded slope around the edge
      Sunken,   // flat floor, sharp step at the edge
   };
   // Depth at normalized distance t from the center (0) to the edge (1), as a fraction of the cup depth
   static float ProfileDepth(const Profile profile, const float t);

   struct Cup
   {
      vector<Vertex2D> outline; // closed polygon in playfield coordinates, scaled by the cup size setting
      FRect bounds;
      vector<Vertex2D> fullOutline; // the light's own outline (cup size 100%)
      FRect fullBounds;
      Vertex2D center; // area centroid
      Shape shape = Shape::Other;
      IEditable* source = nullptr; // the light the cup was derived from
      string name;
   };

   // Find the inserts on the table and add two colliders per insert to the physics engine, using the given
   // playfield collider as the physics material (elasticity, friction, scatter).
   void Build(PinTable* const table, PhysicsEngine* const physics, const HitObject& playfieldMaterial, vector<HitObject*>& colliders); // appends the rim/floor colliders to `colliders`

   // Create the render parts that show the cups (see CuppedInsertsVisual). Must be called before the parts' RenderSetup.
   void SetupVisuals(PinTable* const table);
   // Remove the render parts and restore the table's insert parts. Must be called while the renderer is still alive.
   void ReleaseVisuals();
   // Called every frame with the camera position in playfield coordinates (the painted-insert recess is drawn for it)
   void OnFrame(const Vertex3Ds& eye);

   // Live controls (F12). Cups are routed through physics from the first time they are enabled in a session.
   // Disabling afterwards flattens them (depth 0) rather than removing them, so a ball sitting in a cup is not
   // left embedded below the playfield surface.
   void SetEnabled(const bool enabled);
   bool IsEnabled() const { return m_enabled; }
   void SetDepth(const float depthVPU);
   float GetDepth() const { return m_depth; }
   void SetShapeFilter(const ShapeFilter filter);
   ShapeFilter GetShapeFilter() const { return m_shapeFilter; }
   void SetLook(const Look look);
   Look GetLook() const { return m_look; }
   // Cup size as a fraction of the light's outline (MinSize..1). Tables often draw a light bigger than the insert
   // artwork (it doubles as the glow area); shrinking the cups puts the rim on the painted insert edge.
   void SetSize(const float fraction);
   float GetSize() const { return m_size; }
   static constexpr float MinSize = 0.5f;
   // Setting for the cup size, in percent. Registered by this module rather than in Settings_properties.inl, which
   // is part of the precompiled header (adding to it rebuilds everything).
   static const VPX::Properties::PropertyRegistry::PropId SizePropId;
   void SetProfile(const Profile profile);
   Profile GetProfile() const { return m_profile; }
   static const VPX::Properties::PropertyRegistry::PropId ProfilePropId; // registered here too, see SizePropId
   // Distance from the cup center to its outline in the direction dir (unit vector), 0 if the ray misses it
   float RadiusAlong(const int cup, const Vertex2D& dir) const;
   // Height (<= 0) of a sloped cup's surface at p for the given depth; 0 outside the outline
   float SurfaceHeight(const int cup, const Vertex2D& p, const float depth) const;
   // Visual depth as a multiple of the physics depth (1 = what the physics uses)
   void SetVisualScale(const float scale);
   float GetVisualScale() const { return m_visualScale; }
   // Depth at which cups are drawn, in VPX units (0 when cups are off)
   float GetVisualDepth() const { return m_enabled ? m_depth * m_visualScale : 0.f; }

   // A cup is active when its shape passes the shape filter. Inactive cups play as the flat playfield.
   bool IsActive(const int cup) const { return m_active[cup]; }
   int GetActiveCount() const;
   float GetEffectiveDepth(const int cup) const { return (m_enabled && m_active[cup] && !m_cupState[cup].relaxed) ? m_depth : 0.f; }

   // Called once per physics step (1 ms).
   // Any lip steeper than the playfield slope holds a ball that comes to a dead stop against it. A real machine's
   // vibration shakes such a ball loose; VPX has none, so a cup holding a resting ball for RestTimeMs flattens until
   // the ball has rolled out.
   void StepOneMillisecond(const vector<class Ball *> &balls);

   // True if a ball centered at pos sits over an active cup, in which case the playfield surface colliders must be ignored.
   // Balls centered below the surface are passing underneath (subways) and keep the normal playfield.
   bool IsOverCup(const Vertex3Ds& pos) const { return m_engaged && !m_cups.empty() && pos.z >= 0.f && FindCup(pos.x, pos.y) >= 0; }
   bool IsEngaged() const { return m_engaged; }
   bool Contains(const int cup, const float x, const float y) const;

   const vector<Cup>& GetCups() const { return m_cups; }

   // Outline every cupped insert in the playfield view (CuppedInsertsMarkers setting)
   void DrawMarkers(const std::function<Vertex2D(const Vertex3Ds&)>& project, ImDrawList* const drawList) const;

   static constexpr float MaxDepthMM = 3.f; // must match the CuppedInsertsDepth property range

   bool m_log = false; // log every rim hit with the ball speed before/after (CuppedInsertsLog setting)
   bool m_showMarkers = false;

private:
   int FindCup(const float x, const float y) const;
   void BuildGrid();
   void UpdateActive();
   void UpdateVisuals();

   vector<Cup> m_cups;
   vector<bool> m_active;

   struct CupState
   {
      float restMs = 0.f;    // how long a resting ball has been in the cup
      bool relaxed = false;  // flattened to free a resting ball
      bool occupied = false;
      bool warnedBelow = false; // logged a ball below the floor already (once per cup per session)
   };
   vector<CupState> m_cupState;
   static constexpr float RestSpeed = 0.5f;     // VPU per VP time unit; slower than this counts as resting
   static constexpr float RestTimeMs = 1000.f;

   bool m_enabled = false;
   bool m_engaged = false;
   float m_depth = 0.f; // VPX units
   ShapeFilter m_shapeFilter = ShapeFilter::Circles;
   Look m_look = Look::DipAndShading;
   float m_visualScale = 1.f;
   float m_size = 1.f;
   Profile m_profile = Profile::Dish;

   std::unique_ptr<CuppedInsertsVisual> m_visual;

   // Uniform grid over the cups for fast point lookup: the playfield is tested for every ball on every physics step
   static constexpr float GridCellSize = 64.f;
   float m_gridX0 = 0.f, m_gridY0 = 0.f;
   int m_gridW = 0, m_gridH = 0;
   vector<vector<int>> m_grid;
};

// One cup is two colliders, the sunken floor and the rim, so that a ball resting in the corner between them gets both
// contacts at once (one collider can only report one contact per step, which would make it flicker between the two).
class HitCuppedInsert final : public HitObject
{
public:
   HitCuppedInsert(IEditable* const editable, const CuppedInserts& owner, const int cup, const bool isRim);

   float HitTest(const BallS& ball, const float dtime, CollisionEvent& coll) const override;
   int GetType() const override { return ePlane; }
   void Collide(const CollisionEvent& coll) override;
   void CalcHitBBox() override;
   void DrawUI(std::function<Vertex2D(Vertex3Ds)> project, ImDrawList* drawList, bool fill) const override;

private:
   // Distance from the ball surface to this collider (sunken floor, or closest point of the rim edge) and its normal.
   // Returns false if the rim does not apply (ball centered at or below the playfield surface).
   bool Evaluate(const Vertex3Ds& pos, const float radius, float& dist, Vertex3Ds& normal) const;
   // Floor of a sloped profile: the surface point the ball rests on, searched along the line from the cup center through the ball center
   void EvaluateSlopedFloor(const Vertex3Ds& pos, const float radius, const float depth, float& dist, Vertex3Ds& normal) const;

   const CuppedInserts& m_owner;
   const int m_cup;
   const bool m_isRim;
};
