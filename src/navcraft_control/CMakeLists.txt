cmake_minimum_required(VERSION 3.20)
project(navcraft_control)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(nav_msgs REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(std_msgs REQUIRED)
find_package(std_srvs REQUIRED)
find_package(diagnostic_msgs REQUIRED)
find_package(diagnostic_updater REQUIRED)
find_package(navcraft_interfaces REQUIRED)

add_library(navcraft_control INTERFACE)
target_include_directories(navcraft_control INTERFACE
  "$<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>"
  "$<INSTALL_INTERFACE:include>")

# ---- Unified safety gate ----
add_executable(cmd_vel_safety_gate_node src/safety/cmd_vel_safety_gate_node.cpp)
target_link_libraries(cmd_vel_safety_gate_node navcraft_control)
ament_target_dependencies(cmd_vel_safety_gate_node
  rclcpp geometry_msgs std_msgs std_srvs navcraft_interfaces)

# ---- Teleop & fallback mux ----
add_executable(cmd_vel_mux_node src/teleop/cmd_vel_mux_node.cpp)
target_link_libraries(cmd_vel_mux_node navcraft_control)
ament_target_dependencies(cmd_vel_mux_node
  rclcpp geometry_msgs std_msgs std_srvs navcraft_interfaces)

add_executable(virtual_rc_node src/teleop/virtual_rc_node.cpp)
ament_target_dependencies(virtual_rc_node
  rclcpp geometry_msgs sensor_msgs std_msgs std_srvs)

add_executable(keyboard_teleop_node src/teleop/keyboard_teleop_node.cpp)
ament_target_dependencies(keyboard_teleop_node
  rclcpp geometry_msgs)

# ---- Health monitoring & fault supervision ----
add_executable(system_monitor_node src/diagnostics/system_monitor_node.cpp)
ament_target_dependencies(system_monitor_node
  rclcpp diagnostic_msgs diagnostic_updater nav_msgs navcraft_interfaces sensor_msgs std_msgs)

add_executable(fault_supervisor_node src/diagnostics/fault_supervisor_node.cpp)
ament_target_dependencies(fault_supervisor_node
  rclcpp navcraft_interfaces std_srvs)

install(TARGETS navcraft_control
  EXPORT export_navcraft_control)

install(TARGETS
  cmd_vel_safety_gate_node
  cmd_vel_mux_node
  virtual_rc_node
  keyboard_teleop_node
  system_monitor_node
  fault_supervisor_node
  DESTINATION lib/${PROJECT_NAME})

install(DIRECTORY include/
  DESTINATION include)

install(DIRECTORY config launch
  DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_cmake_gtest REQUIRED)
  find_package(launch_testing_ament_cmake REQUIRED)
  ament_add_gtest(cmd_vel_safety_test test/cmd_vel_safety_test.cpp)
  target_link_libraries(cmd_vel_safety_test navcraft_control)
  ament_target_dependencies(cmd_vel_safety_test geometry_msgs)
  add_launch_test(test/test_fault_supervisor.launch.py TIMEOUT 30)
endif()

ament_export_targets(export_navcraft_control HAS_LIBRARY_TARGET)
ament_export_include_directories(include)
ament_export_dependencies(
  rclcpp geometry_msgs nav_msgs sensor_msgs std_msgs std_srvs
  diagnostic_msgs diagnostic_updater navcraft_interfaces)
ament_package()
