cmake_minimum_required(VERSION 3.20)
project(navcraft_autonomy)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(ament_cmake REQUIRED)
find_package(ament_index_cpp REQUIRED)
find_package(rclcpp REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(nav_msgs REQUIRED)
find_package(std_msgs REQUIRED)
find_package(tf2 REQUIRED)
find_package(tf2_geometry_msgs REQUIRED)
find_package(navcraft_interfaces REQUIRED)

# ---- Map & zone catalog libraries ----
add_library(navcraft_autonomy_map_catalog
  src/navigation/map_catalog.cpp)
target_include_directories(navcraft_autonomy_map_catalog PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>)

add_library(navcraft_autonomy_zone_catalog
  src/navigation/zone_catalog.cpp)
target_include_directories(navcraft_autonomy_zone_catalog PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>)

add_library(navcraft_autonomy_zone_filter_masks
  src/navigation/zone_filter_masks.cpp)
target_include_directories(navcraft_autonomy_zone_filter_masks PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>)
target_link_libraries(navcraft_autonomy_zone_filter_masks
  navcraft_autonomy_zone_catalog)

add_executable(map_manager_node src/navigation/map_manager_node.cpp)
target_link_libraries(map_manager_node
  navcraft_autonomy_map_catalog
  navcraft_autonomy_zone_catalog)
ament_target_dependencies(map_manager_node
  ament_index_cpp rclcpp navcraft_interfaces std_msgs)

add_executable(export_zone_filter_masks src/navigation/export_zone_filter_masks.cpp)
target_link_libraries(export_zone_filter_masks
  navcraft_autonomy_zone_catalog
  navcraft_autonomy_zone_filter_masks)

# ---- Standalone path tracking controllers ----
add_executable(path_publisher_node src/tracking/path_publisher_node.cpp)
target_include_directories(path_publisher_node PRIVATE include)
ament_target_dependencies(path_publisher_node rclcpp geometry_msgs nav_msgs)

add_executable(pure_pursuit_controller_node src/tracking/pure_pursuit_controller_node.cpp)
target_include_directories(pure_pursuit_controller_node PRIVATE include)
ament_target_dependencies(pure_pursuit_controller_node
  rclcpp geometry_msgs nav_msgs tf2 tf2_geometry_msgs navcraft_interfaces)

add_executable(stanley_controller_node src/tracking/stanley_controller_node.cpp)
target_include_directories(stanley_controller_node PRIVATE include)
ament_target_dependencies(stanley_controller_node
  rclcpp geometry_msgs nav_msgs tf2 tf2_geometry_msgs navcraft_interfaces)

install(DIRECTORY launch config maps
  DESTINATION share/${PROJECT_NAME})

install(DIRECTORY include/
  DESTINATION include)

install(TARGETS
    navcraft_autonomy_map_catalog
    navcraft_autonomy_zone_catalog
    navcraft_autonomy_zone_filter_masks
  EXPORT export_navcraft_autonomy
  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION bin)

install(TARGETS
  map_manager_node
  export_zone_filter_masks
  path_publisher_node
  pure_pursuit_controller_node
  stanley_controller_node
  DESTINATION lib/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_cmake_gtest REQUIRED)
  find_package(launch_testing_ament_cmake REQUIRED)
  ament_add_gtest(map_catalog_test test/map_catalog_test.cpp)
  target_link_libraries(map_catalog_test navcraft_autonomy_map_catalog)
  ament_add_gtest(zone_catalog_test test/zone_catalog_test.cpp)
  target_link_libraries(zone_catalog_test navcraft_autonomy_zone_catalog)
  ament_add_gtest(zone_filter_masks_test test/zone_filter_masks_test.cpp)
  target_link_libraries(zone_filter_masks_test navcraft_autonomy_zone_filter_masks)
  ament_add_gtest(tracking_math_test test/tracking_math_test.cpp)
  target_include_directories(tracking_math_test PRIVATE include)
  add_launch_test(test/test_tracking_speed.launch.py TIMEOUT 60)
  add_launch_test(test/test_slam_mock_runtime.launch.py TIMEOUT 45)
  add_launch_test(test/test_nav2_mock_runtime.launch.py TIMEOUT 150)
endif()

ament_export_include_directories(include)
ament_export_targets(export_navcraft_autonomy HAS_LIBRARY_TARGET)
ament_package()
