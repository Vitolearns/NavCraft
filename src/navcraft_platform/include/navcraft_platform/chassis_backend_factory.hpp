#pragma once

#include <memory>
#include <string>

#include "navcraft_platform/chassis_backend.hpp"

namespace navcraft_platform {

std::unique_ptr<ChassisBackend> CreateChassisBackend(
    const std::string& backend, const ChassisBackendConfig& config);

}  // namespace navcraft_platform
