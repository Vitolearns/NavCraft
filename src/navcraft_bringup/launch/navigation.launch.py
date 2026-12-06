from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    def include(package, filename, args):
        return IncludeLaunchDescription(PythonLaunchDescriptionSource(PathJoinSubstitution([
            FindPackageShare(package), 'launch', filename])), launch_arguments=args.items())
    return LaunchDescription([
        DeclareLaunchArgument('gui', default_value='true'),
        DeclareLaunchArgument('use_rviz', default_value='true'),
        include('navcraft_platform', 'sim.launch.py', {
            'gui': LaunchConfiguration('gui'), 'navigation_fusion': 'true'}),
        include('navcraft_autonomy', 'nav.launch.py', {'use_sim_time': 'true'}),
        include('navcraft_autonomy', 'map_manager.launch.py', {}),
        Node(package='navcraft_mission', executable='navigate_sequence_server_node',
             parameters=[{'use_sim_time': True}], output='screen'),
        Node(package='navcraft_control', executable='cmd_vel_safety_gate_node',
             parameters=[{
                 'input_topic': '/nav2_cmd_vel',
                 'require_mission_running': True,
                 'watchdog_timeout_ms': 300,
                 'state_timeout_ms': 300,
                 'max_linear_x_mps': 0.5,
                 'max_angular_z_radps': 1.2,
                 'zero_unused_axes': True,
             }], output='screen'),
        Node(package='rviz2', executable='rviz2', condition=IfCondition(LaunchConfiguration('use_rviz')),
             arguments=['-d', PathJoinSubstitution([FindPackageShare('navcraft_platform'), 'rviz', 'navigation.rviz'])],
             parameters=[{'use_sim_time': True}], output='screen'),
    ])
