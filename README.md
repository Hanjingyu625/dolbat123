# dolbatV

돌밭 2027 삼각 궤도 로봇용 ROS 2 워크스페이스. JECS Intel i7 PC와 개발 PC에서 Ubuntu 24.04 / ROS 2 Jazzy를 기준으로 사용한다.

**현재 실행 범위는 모의 구동까지다.** DualShock 4 입력으로 좌우 궤도 속도와 가상 관절 위치를 확인할 수 있다. 모터에 CAN 명령을 보내거나 다이나믹셀 포트를 열지 않는다. 카메라는 별도 실행한다.

## 바로 실행하기

저장소 루트에서 실행한다. ROS 2와 colcon, joy가 설치된 환경을 기준으로 한다.

```bash
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
source install/setup.bash
./scripts/devices.sh
ros2 launch dolbat_bringup robot.launch.py joy:=true
```

다른 터미널에서도 저장소 루트에서 환경을 불러온다. 아래 명령 중 하나로 입력 또는 출력을 확인한다.

```bash
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 topic echo /joy
ros2 topic echo /mock/tracks
ros2 topic echo /mock/joint_states
```

컨트롤러가 없으면 다음 테스트로 전진, 입력 중단, 재시작 잠금, 팔 조작과 오래된 입력 거부를 확인한다. 테스트가 별도 ROS 도메인에서 모의 노드를 자동으로 실행하고 종료한다.

```bash
colcon test --return-code-on-test-failure
colcon test-result --verbose
```

## DualShock 4

[joy의 SDL 매핑](https://github.com/ros-drivers/joystick_drivers/tree/ros2/joy)을 쓰는 `game_controller_node` 기준이다. 시작할 때 스틱을 중앙에 두고 L1과 R1을 모두 놓는다. USB 또는 블루투스 연결 후 `/joy`에서 축 방향과 버튼 번호를 확인한다.

| 조작 | 동작 |
| --- | --- |
| L1 누른 채 왼쪽 스틱 위·아래 | 전진·후진 |
| L1 누른 채 오른쪽 스틱 좌·우 | 좌회전·우회전 |
| R1 누른 채 왼쪽 스틱 중립에서 방향키 좌·우 | 이전·다음 관절 선택 |
| R1 누른 채 왼쪽 스틱 위·아래 | 선택한 관절의 각속도 조절 |
| L1과 R1 모두 놓기 | 주행과 팔 속도 명령을 0으로 전환 |

두 버튼을 동시에 누르거나, 바로 다른 모드로 바꾸거나, 입력이 0.25초 이상 끊기면 잠긴다. 두 버튼을 놓고 스틱을 중앙으로 돌린 뒤 다시 시작한다. 이 처리는 ROS 명령에만 적용된다. 물리 비상정지와 드라이버 자체 통신 시간 초과 처리는 실기체에서 별도로 검증해야 한다.

## 패키지와 토픽

| 패키지 | 역할 |
| --- | --- |
| [dolbat_interfaces](src/dolbat_interfaces/msg) | 좌우 선속도와 관절 속도 메시지 |
| [dolbat_control](src/dolbat_control/dolbat_control) | 게임패드 매핑, 모드 전환, 차동 구동 계산 |
| [dolbat_hardware](src/dolbat_hardware/dolbat_hardware) | 모의 구동기와 Classical CAN 수신 도구 |
| [dolbat_bringup](src/dolbat_bringup) | 실행 파일, 장치 설정, 통합 테스트 |

```text
/joy  sensor_msgs/Joy
 └─ ds4
    ├─ /cmd_vel  geometry_msgs/TwistStamped
    │   └─ tracks → /tracks/command  dolbat_interfaces/TrackCommand
    │                 └─ mock_hardware → /mock/tracks
    └─ /arm/jog  dolbat_interfaces/ArmJog
        └─ mock_hardware → /mock/joint_states  sensor_msgs/JointState
```

`robot.launch.py`의 기본값은 `joy:=false`다. 별도 입력 장치를 쓰면 현재 시각을 헤더에 넣은 Joy 메시지를 주기적으로 발행한다. 모의 출력은 궤도 명령과 관절 속도 적분값이며 실제 센서 피드백이 아니다.

[robot.yaml](src/dolbat_bringup/config/robot.yaml)의 궤도 중심 간격 0.50 m, 최대 궤도 속도 0.50 m/s, 회전 관절 4개는 시험용 값이다. 좌우 속도는 차동 구동 모델로 계산하고 한쪽이라도 제한을 넘으면 같은 비율로 낮춘다. 궤도 미끄러짐, 팔 기구학과 관절 한계는 모델링하지 않는다.

개별 설정은 Git이 무시하는 `local/`에 둔다.

```bash
mkdir -p local
cp --update=none src/dolbat_bringup/config/robot.yaml local/robot.yaml
ros2 launch dolbat_bringup robot.launch.py joy:=true config:="$PWD/local/robot.yaml"
```

## 카메라 연결

카메라를 사용할 PC에만 드라이버를 설치한다. [RealSense ROS](https://github.com/realsenseai/realsense-ros)와 [usb_cam](https://github.com/ros-drivers/usb_cam)에서 지원하는 장치 및 영상 형식을 확인한다.

```bash
sudo apt update
sudo apt install ros-jazzy-realsense2-camera ros-jazzy-usb-cam v4l-utils
mkdir -p local
cp --update=none src/dolbat_bringup/config/cameras.yaml local/cameras.yaml
./scripts/devices.sh
```

[카메라 설정 예시](src/dolbat_bringup/config/cameras.yaml)를 복사한 뒤 `local/cameras.yaml`을 수정한다. 값이 비어 있는 장치는 실행하지 않는다.

| 키 | 입력값 | ROS 네임스페이스 |
| --- | --- | --- |
| d455 | D455 일련번호를 따옴표로 감싼 문자열 | /cameras/d455 |
| d435i | D435i 일련번호를 따옴표로 감싼 문자열. 기본 IMU 활성화 | /cameras/d435i |
| left | 왼쪽 Logitech 영상 장치 경로 | /cameras/left |
| right | 오른쪽 Logitech 영상 장치 경로 | /cameras/right |

RealSense 일련번호 앞에는 실행 코드가 자동으로 밑줄을 붙인다. 동일 모델의 Logitech 두 대는 고정 USB 포트의 `/dev/v4l/by-path/...-video-index0`를 권장한다. `v4l2-ctl -d 장치경로 --list-formats-ext`로 지원 해상도와 프레임률을 확인한다.

```bash
ros2 launch dolbat_bringup cameras.launch.py config:="$PWD/local/cameras.yaml"
# 다른 터미널
ros2 topic list | grep '^/cameras/'
```

## 실기체 연결 전 확인할 사항

- 주행 모터는 X8 120으로 추정한다. 모델명, 드라이버 매뉴얼, CAN 종류와 비트레이트, 좌우 ID, 명령 단위, 감속비, 스프로킷 유효 반경과 정지 절차를 확인한 뒤 `/tracks/command`를 받는 드라이버를 추가한다.
- 다이나믹셀은 모델별 통신 방식, 어댑터와 장치 경로, 전송 속도, 프로토콜 버전, 관절별 ID, 영점, 방향과 범위를 확인한 뒤 `/arm/jog`에 연결한다.
- 카메라 장착 위치와 방향이 정해지면 실측한 외부 파라미터와 TF를 추가한다.

이미 설정된 Classical CAN 장치에서 프레임 ID와 데이터를 읽으려면 다음 명령을 사용한다. 이 도구는 인터페이스 설정을 바꾸거나 송신하지 않는다.

```bash
ros2 run dolbat_hardware can_monitor can0
```

## 새 개발 PC와 GitHub

ROS 2 Jazzy 설치 후 아래 명령으로 기본 의존성을 설치한다. rosdep을 처음 쓰는 PC는 `sudo rosdep init`을 한 번 실행한다.

```bash
source /opt/ros/jazzy/setup.bash
sudo apt install python3-colcon-common-extensions python3-rosdep
rosdep update
rosdep install --from-paths src --ignore-src -r -y --rosdistro jazzy
```

[GitHub Actions](.github/workflows/ros.yml)는 push와 pull request에서 하드웨어 없이 빌드와 테스트를 실행한다. `build/`, `install/`, `log/`, `local/`, 녹화 데이터와 모델 가중치는 Git에서 제외한다. 패키지 관리자 연락처는 예시 값이다. 배포 전 팀 연락처와 라이선스를 확정한다.
