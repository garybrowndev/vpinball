// license:GPLv3+

#pragma once

#include "InGameUIPage.h"

namespace VPX::InGameUI
{

class PlayfieldWearSettingsPage final : public InGameUIPage
{
public:
   PlayfieldWearSettingsPage();

private:
   void BuildPage() override;
};

}
