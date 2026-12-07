// license:GPLv3+

#include "core/stdafx.h"
#include "PlayfieldWearSettingsPage.h"

#include "physics/CuppedInserts.h"
#include "physics/PhysicsEngine.h"

namespace VPX::InGameUI
{

PlayfieldWearSettingsPage::PlayfieldWearSettingsPage()
   : InGameUIPage("Playfield Wear"s, "Simulate the wear of a well played machine"s, SaveMode::Both)
{
}

void PlayfieldWearSettingsPage::BuildPage()
{
   CuppedInserts& cups = m_player->m_physics->GetCuppedInserts();

   int nByShape[3] {};
   for (const CuppedInserts::Cup& cup : cups.GetCups())
      nByShape[(int)cup.shape]++;
   AddItem(std::make_unique<InGameUIItem>(InGameUIItem::LabelType::Info,
      std::format("{} inserts on this table: {} circles, {} ovals, {} other shapes", cups.GetCups().size(), nByShape[0], nByShape[1], nByShape[2])));

   AddItem(std::make_unique<InGameUIItem>( //
      Settings::m_propPlayer_CuppedInserts, //
      [&cups]() { return cups.IsEnabled(); }, //
      [&cups](bool v) { cups.SetEnabled(v); }));

   AddItem(std::make_unique<InGameUIItem>( //
      Settings::m_propPlayer_CuppedInsertsDepth, 1.f, "%.2f mm"s, //
      [&cups]() { return VPUTOMM(cups.GetDepth()); }, //
      [&cups](float, float v) { cups.SetDepth(MMTOVPU(v)); }));

   AddItem(std::make_unique<InGameUIItem>( //
      CuppedInserts::ProfilePropId, //
      [&cups]() { return (int)cups.GetProfile(); }, //
      [&cups](int, int v) { cups.SetProfile(static_cast<CuppedInserts::Profile>(v)); }));

   AddItem(std::make_unique<InGameUIItem>( //
      CuppedInserts::SizePropId, 1.f, "%.0f%%"s, //
      [&cups]() { return cups.GetSize() * 100.f; }, //
      [&cups](float, float v) { cups.SetSize(v / 100.f); }));

   AddItem(std::make_unique<InGameUIItem>( //
      Settings::m_propPlayer_CuppedInsertsShapes, //
      [&cups]() { return (int)cups.GetShapeFilter(); }, //
      [&cups](int, int v) { cups.SetShapeFilter(static_cast<CuppedInserts::ShapeFilter>(v)); }));

   AddItem(std::make_unique<InGameUIItem>( //
      Settings::m_propPlayer_CuppedInsertsLook, //
      [&cups]() { return (int)cups.GetLook(); }, //
      [&cups](int, int v) { cups.SetLook(static_cast<CuppedInserts::Look>(v)); }));

   AddItem(std::make_unique<InGameUIItem>( //
      Settings::m_propPlayer_CuppedInsertsVisualScale, 1.f, "%.2fx"s, //
      [&cups]() { return cups.GetVisualScale(); }, //
      [&cups](float, float v) { cups.SetVisualScale(v); }));

   AddItem(std::make_unique<InGameUIItem>( //
      Settings::m_propPlayer_CuppedInsertsMarkers, //
      [&cups]() { return cups.m_showMarkers; }, //
      [&cups](bool v) { cups.m_showMarkers = v; }));

   AddItem(std::make_unique<InGameUIItem>( //
      Settings::m_propPlayer_CuppedInsertsLog, //
      [&cups]() { return cups.m_log; }, //
      [&cups](bool v) { cups.m_log = v; }));
}

}
