cmake_minimum_required(VERSION 3.20)
project(navcraft_platform)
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
find_package(tf2 REQUIRED)
find_package(tf2_ros REQUIRED)
find_package(navcraft_interfaces REQUIRED)
find_package(hardware_interface REQUIRED)
find_package(pluginlib REQUIRED)
find_package(rclcpp_lifecycle REQUIRED)

# ---- Hardware abstraction library & ros2_control plugin ----
add_library(navcraft_platform_backends
  src/hardware/chassis_backend_factory.cpp
  src/hardware/chassis_kinematics.cpp
  src/hardware/chassis_packet.cpp
  src/hardware/chassis_system_adapter.cpp
  src/hardware/mock_backend.cpp
  src/hardware/serial_backend.cpp
  src/hardware/udp_backend.cpp)
target_include_directories(navcraft_platform_backends PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>)
set_target_properties(navcraft_platform_backends PROPERTIES POSITION_INDEPENDENT_CODE ON)

add_library(robot_chassis_hardware SHARED
  src/hardware/chassis_hardware_interface.cpp)
target_link_libraries(robot_chassis_hardware navcraft_platform_backends)
ament_target_dependencies(robot_chassis_hardware
  hardware_interface pluginlib rclcpp rclcpp_lifecycle)
pluginlib_export_plugin_description_file(hardware_interface navcraft_platform_plugins.xml)

add_executable(chassis_driver_node src/hardware/chassis_driver_node.cpp)
target_link_libraries(chassis_driver_node navcraft_platform_backends)
ament_target_dependencies(chassis_driver_node
  rclcpp geometry_msgs nav_msgs sensor_msgs std_srvs tf2_ros navcraft_interfaces)

add_executable(chassis_simulator_node src/hardware/chassis_simulator_node.cpp)
target_link_libraries(chassis_simulator_node navcraft_platform_backends)
ament_target_dependencies(chassis_simulator_node rclcpp)

add_executable(odom_path_recorder_node src/hardware/odom_path_recorder_node.cpp)
ament_target_dependencies(odom_path_recorder_node rclcpp nav_msgs std_srvs)

# ---- Sensor normalization & parsers ----
add_executable(laser_filter_node src/sensors/laser_filter_node.cpp)
ament_target_dependencies(laser_filter_node
  rclcpp sensor_msgs diagnostic_msgs diagnostic_updater)

add_executable(imu_filter_node src/sensors/imu_filter_node.cpp)
ament_target_dependencies(imu_filter_node
  rclcpp sensor_msgs diagnostic_msgs diagnostic_updater)

add_executable(fake_scan_node src/sensors/fake_scan_node.cpp)
ament_target_dependencies(fake_scan_node rclcpp sensor_msgs)

add_executable(imu_100d4_parser_node src/sensors/imu_100d4_parser_node.cpp)
ament_target_dependencies(imu_100d4_parser_node rclcpp sensor_msgs std_msgs std_srvs)

# ---- Gazebo simulation odometry projection ----
add_library(planar_odometry src/simulation/planar_odometry.cpp)
target_include_directories(planar_odometry PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>)
ament_target_dependencies(planar_odometry nav_msgs tf2)

add_executable(gazebo_odom_tf_node src/simulation/gazebo_odom_tf_node.cpp)
target_link_libraries(gazebo_odom_tf_node planar_odometry)
ament_target_dependencies(gazebo_odom_tf_node rclcpp geometry_msgs nav_msgs tf2_ros)

# ---- Install ----
install(TARGETS navcraft_platform_backends robot_chassis_hardware planar_odometry
  EXPORT export_navcraft_platform
  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION bin)

install(TARGETS
  chassis_driver_node
  chassis_simulator_node
  odom_path_recorder_node
  laser_filter_node
  imu_filter_node
  fake_scan_node
  imu_100d4_parser_node
  gazebo_odom_tf_node
  DESTINATION lib/${PROJECT_NAME})

install(DIRECTORY include/
  DESTINATION include)

install(DIRECTORY config launch media rviz urdf worlds
  DESTINATION share/${PROJECT_NAME})

install(FILES navcraft_platform_plugins.xml
  DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_cmake_gtest REQUIRED)
  find_package(launch_testing_ament_cmake REQUIRED)
  ament_add_gtest(chassis_packet_test test/chassis_packet_test.cpp)
  target_link_libraries(chassis_packet_test navcraft_platform_backends)
  ament_add_gtest(chassis_system_adapter_test test/chassis_system_adapter_test.cpp)
  target_link_libraries(chassis_system_adapter_test navcraft_platform_backends)
  ament_add_gtest(chassis_hardware_interface_test test/chassis_hardware_interface_test.cpp)
  target_link_libraries(chassis_hardware_interface_test robot_chassis_hardware)
  ament_target_dependencies(chassis_hardware_interface_test
    hardware_interface rclcpp rclcpp_lifecycle)
  ament_add_gtest(planar_odometry_test test/planar_odometry_test.cpp)
  target_link_libraries(planar_odometry_test planar_odometry)
  ament_target_dependencies(planar_odometry_test nav_msgs tf2)
  add_launch_test(test/test_navigation_ekf.launch.py TIMEOUT 40)
endif()

ament_export_include_directories(include)
ament_export_targets(export_navcraft_platform HAS_LIBRARY_TARGET)
ament_export_dependencies(hardware_interface pluginlib nav_msgs tf2)
ament_package()
