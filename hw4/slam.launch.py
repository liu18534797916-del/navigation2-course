"""SLAM SCOUT: slam_toolbox (online sync) + map_saver + lifecycle_manager.

Параметры — scout_navigation/config/slam_toolbox.yaml.
Два исследуемых в HW4 параметра переопределяются аргументами запуска:

  ros2 launch scout_navigation slam.launch.py                      # по умолчанию
  ros2 launch scout_navigation slam.launch.py do_loop_closing:=false
  ros2 launch scout_navigation slam.launch.py minimum_time_interval:=0.0
  ros2 launch scout_navigation slam.launch.py do_loop_closing:=false minimum_time_interval:=0.0
"""
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.descriptions import ParameterFile
from nav2_common.launch import RewrittenYaml, ReplaceString


def generate_launch_description():
    namespace = LaunchConfiguration('namespace')
    use_sim_time = LaunchConfiguration('use_sim_time')
    params_file = LaunchConfiguration('params_file')
    do_loop_closing = LaunchConfiguration('do_loop_closing')
    minimum_time_interval = LaunchConfiguration('minimum_time_interval')

    declare_namespace_cmd = DeclareLaunchArgument(
        name='namespace', default_value='scout', description='Top-level namespace')
    declare_use_sim_time_cmd = DeclareLaunchArgument(
        name='use_sim_time', default_value='true', description='Use simulation clock')
    declare_params_file_cmd = DeclareLaunchArgument(
        name='params_file',
        default_value=os.path.join(
            get_package_share_directory('scout_navigation'), 'config', 'slam_toolbox.yaml'),
        description='SLAM parameters yaml')
    # HW4: параметры из таблицы задания
    declare_do_loop_closing_cmd = DeclareLaunchArgument(
        name='do_loop_closing', default_value='true',
        description='HW4: search for loop closures')
    declare_minimum_time_interval_cmd = DeclareLaunchArgument(
        name='minimum_time_interval', default_value='0.5',
        description='HW4: min interval between processed scans, s')

    # Сначала подставляем <robot_namespace> -> /scout, затем корневой ключ ns
    remapped_params = ReplaceString(
        source_file=params_file,
        replacements={'<robot_namespace>': ('/', namespace)})
    configured_params = ParameterFile(
        RewrittenYaml(source_file=remapped_params, root_key=namespace,
                      param_rewrites={
                          'use_sim_time': use_sim_time,
                          'do_loop_closing': do_loop_closing,
                          'minimum_time_interval': minimum_time_interval,
                      },
                      convert_types=True),
        allow_substs=True)

    remappings = [('/tf', 'tf'), ('/tf_static', 'tf_static'),
                  ('/scan', 'scan'), ('/map', 'map'), ('/map_metadata', 'map_metadata')]

    map_saver_cmd = Node(
        package='nav2_map_server', executable='map_saver_server', name='map_saver',
        output='screen', namespace=namespace, parameters=[configured_params],
        remappings=remappings, respawn_delay=2.0)

    slam_toolbox_cmd = Node(
        package='slam_toolbox', executable='sync_slam_toolbox_node', name='slam_toolbox',
        output='screen', namespace=namespace, parameters=[configured_params],
        remappings=remappings)

    lifecycle_manager_cmd = Node(
        package='nav2_lifecycle_manager', executable='lifecycle_manager',
        name='lifecycle_manager_slam', output='screen', namespace=namespace,
        parameters=[configured_params])

    ld = LaunchDescription()
    ld.add_action(declare_namespace_cmd)
    ld.add_action(declare_use_sim_time_cmd)
    ld.add_action(declare_params_file_cmd)
    ld.add_action(declare_do_loop_closing_cmd)
    ld.add_action(declare_minimum_time_interval_cmd)
    ld.add_action(map_saver_cmd)
    ld.add_action(slam_toolbox_cmd)
    ld.add_action(lifecycle_manager_cmd)
    return ld
