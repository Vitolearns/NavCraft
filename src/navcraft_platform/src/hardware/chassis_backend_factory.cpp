#include "navcraft_platform/chassis_backend_factory.hpp"

#include "navcraft_platform/mock_backend.hpp"
#include "navcraft_platform/serial_backend.hpp"
#include "navcraft_platform/udp_backend.hpp"

namespace navcraft_platform {

std::unique_ptr<ChassisBackend> CreateChassisBackend(
    const std::string& backend, const ChassisBackendConfig& config) {
  if (backend == "serial") {
    return std::make_unique<SerialBackend>(config);
  }
  if (backend == "udp") {
    return std::make_unique<UdpBackend>(config);
  }
  return std::make_unique<MockBackend>();
}

}  // namespace navcraft_platform
