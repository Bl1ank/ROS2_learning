import os
import launch
import launch_ros
from ament_index_python.packages import get_package_share_directory
from launch.actions import IncludeLaunchDescription, RegisterEventHandler
from launch.event_handlers import OnProcessExit
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import Command, LaunchConfiguration
from launch_ros.parameter_descriptions import ParameterValue

def generate_launch_description():

    pkg_share = get_package_share_directory('fishbot_description')
    default_model_path = os.path.join(pkg_share, 'urdf', 'fishbot', 'fishbot.urdf.xacro')
    default_world_path = os.path.join(pkg_share, 'world', 'custom_home.world')
    # 为 Launch 声明参数
    action_declare_arg_model_path = launch.actions.DeclareLaunchArgument(
        name='model', default_value=default_model_path,
        description='URDF 的绝对路径')
    # 获取文件内容生成新的参数
    robot_description = ParameterValue(
        Command(['xacro ', LaunchConfiguration('model')]),
        value_type=str)
  	
    robot_state_publisher_node = launch_ros.actions.Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        parameters=[{'robot_description': robot_description,
                     'use_sim_time': True}],
    )

    # 通过 IncludeLaunchDescription 包含另外一个 launch 文件
    launch_gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(
            get_package_share_directory('ros_gz_sim'),
            'launch', 'gz_sim.launch.py')),
        launch_arguments={
            'gz_args': f'-r -v 4 {default_world_path}'
        }.items(),
    )
    # 请求 Gazebo 加载机器人
    spawn_entity_node = launch_ros.actions.Node(
        package='ros_gz_sim',
        executable='create',
        arguments=['-topic', '/robot_description',
                   '-name', 'fishbot',
                   '-world', 'default'],
        output='screen',
    )
    # 桥接ROS2和Gazebo的消息
    bridge_node = launch_ros.actions.Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock',
            '/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan',
            '/imu@sensor_msgs/msg/Imu[gz.msgs.IMU',
            '/camera/image@sensor_msgs/msg/Image[gz.msgs.Image',
            '/camera/depth_image@sensor_msgs/msg/Image[gz.msgs.Image',
            '/camera/camera_info@sensor_msgs/msg/CameraInfo[gz.msgs.CameraInfo',
            '/camera/points@sensor_msgs/msg/PointCloud2[gz.msgs.PointCloudPacked',
            '/odom@nav_msgs/msg/Odometry[gz.msgs.Odometry',
            '/model/fishbot/pose@tf2_msgs/msg/TFMessage[gz.msgs.Pose_V',
        ],
        remappings=[('/model/fishbot/pose', '/tf')],
        output='screen',
    )

    # 加载并激活 fishbot_joint_state_broadcaster 控制器
    load_joint_state_controller = launch_ros.actions.Node(
        package='controller_manager', executable='spawner',
        arguments=['fishbot_joint_state_broadcaster',
                   '--controller-manager', '/controller_manager'],
        output='screen',
    )

    '''
    # ！！力控尚未添加
    # 加载并激活 fishbot_effort_controller 控制器
    load_fishbot_effort_controller = launch_ros.actions.Node(
        package='controller_manager', executable='spawner',
        arguments=['fishbot_effort_controller',
                   '--controller-manager', '/controller_manager'],
        output='screen',
    )
    '''

    load_diff_drive_controller = launch_ros.actions.Node(
        package='controller_manager', executable='spawner',
        arguments=['fishbot_diff_drive_controller',
                   '--controller-manager', '/controller_manager'],
        output='screen',
    )
    
    return launch.LaunchDescription([
        action_declare_arg_model_path,
        robot_state_publisher_node,
        launch_gazebo,
        spawn_entity_node,
        bridge_node,
        RegisterEventHandler(
            OnProcessExit(target_action=spawn_entity_node,
                          on_exit=[load_joint_state_controller])),
        RegisterEventHandler(
            OnProcessExit(target_action=load_joint_state_controller,
                          on_exit=[load_diff_drive_controller])),
    ])
