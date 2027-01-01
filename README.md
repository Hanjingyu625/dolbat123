# dolbatV

돌밭 2027 삼각 궤도 로봇용 ROS 2 워크스페이스. JECS Intel i7 PC와 개발 PC에서 Ubuntu 24.04 / ROS 2 Jazzy를 기준으로 사용한다.

**현재 실행 범위는 모의 구동까지다.** DualShock 4 입력으로 좌우 궤도 속도와 가상 관절 위치를 확인할 수 있다. 모터에 CAN 명령을 보내거나 다이나믹셀 포트를 열지 않는다. 카메라는 별도 실행한다.

## 이더넷 조종석

JECS에서 영상과 제어 노드를 실행하고 조종석 노트북에는 DualShock 4를 연결한다. 노트북에는 SSH 클라이언트와 Gamepad API 지원 브라우저만 있으면 된다. 아래 예시의 두 PC는 서로 이더넷으로 통신할 수 있어야 하고 JECS에 SSH 로그인이 가능해야 한다.

### JECS에서 실행

최초 한 번 아래 빌드 절차를 마치고 [카메라 설정](#카메라-연결)에 실제 장치 정보를 넣는다. 각 터미널은 워크스페이스 루트에서 시작한다.

```bash
# 터미널 1
source install/setup.bash
ros2 launch dolbat_bringup cameras.launch.py config:="$PWD/local/cameras.yaml"
```

```bash
# 터미널 2
source install/setup.bash
ros2 launch dolbat_bringup robot.launch.py remote:=true
```

### 조종석 노트북에서 연결

아래 계정과 IP를 JECS의 실제 값으로 바꾼다. SSH 창은 연결 중 열어 둔다.

```bash
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8080:127.0.0.1:8080 robot@192.168.10.2
```

1. Chrome에서 [http://127.0.0.1:8080](http://127.0.0.1:8080)을 연다. 입력 검증에 이 주소와 포트를 사용한다.
2. D455, D435i, 좌우 Logitech 컬러 화면을 확인한다. 타일을 클릭하면 확대하거나 복귀한다.
3. **패드 연결**을 누른다. 패드 버튼을 한 번 누르고 스틱과 버튼을 중립으로 두면 조작할 수 있다. 브라우저 표준 매핑을 지원하는 패드 한 대와 탭 한 개를 사용한다.
4. 창이 포커스를 잃거나 패드가 끊기면 입력이 해제된다. 다시 연결하고 중립으로 복귀한다.

[station.yaml](src/dolbat_bringup/config/station.yaml)에서 영상 토픽, JPEG 품질(75), 최대 가로폭(800 px), 인코딩 상한(15 fps)을 조정한다. 로컬 설정은 `remote:=true station_config:="$PWD/local/station.yaml"`로 지정한다. 포트를 바꾸면 SSH 양쪽 포트와 브라우저 주소도 함께 바꾼다.

- 서버는 JECS의 127.0.0.1에서만 열린다. 브라우저는 카메라별 최신 JPEG 한 장씩 요청한다. 깊이 영상과 ROS 통신은 JECS에 남는다.
- 원격 수동 입력에는 화면에 그린 최근 프레임 ID가 필요하다. 4분할에서는 한 대 이상, 확대 중에는 해당 카메라가 기준이다. 촬영 후 0.5초가 지난 프레임으로는 움직일 수 없다. 영상이 없을 때도 SHARE로 수동 복귀와 정지 요청을 보낼 수 있다.
- 영상이 끊겨 입력이 차단되면 마지막 수동 명령도 기본 0.25초 후 만료된다. 표시 지연과 실제 정지 거리는 실기체에서 측정해야 한다. **자율 모드에서는 영상이나 조종석 연결이 끊겨도 유효한 자율 명령이 계속 들어오면 주행 명령이 유지된다.**
- 영상이 없으면 JECS에서 `ros2 topic list | grep /cameras/`로 토픽명과 `ros2 topic hz`로 수신 상태를 확인한다. 센서 시각은 JECS의 ROS 시계 기준이어야 한다.

## 수동과 자율 전환

시작 모드는 수동이다. **중립에서 OPTIONS**를 누르면 자율, **SHARE**를 누르면 수동으로 전환한다. 모드를 바꿀 때 주행과 팔을 먼저 정지하고, 전환 이전 시각의 명령은 무시한다. 수동으로 돌아온 뒤에는 버튼과 스틱을 한 번 놓는다. JECS 터미널에서도 전환과 상태 확인이 가능하다.

```bash
ros2 service call /control/set_auto std_srvs/srv/SetBool "{data: true}"
ros2 service call /control/set_auto std_srvs/srv/SetBool "{data: false}"
ros2 topic echo /control/mode
```

[자율주행 개발 가이드](src/dolbat_autonomy/README.md)에 카메라 없이 실행할 수 있는 데모와 구간별 개발 방법을 정리했다. `robot.launch.py`에 `autonomy:=true`를 붙이면 미션 관리자가 함께 시작된다. 기본 미션은 `idle`이다. 다섯 대회 미션은 아직 정지 상태이며 모의 영상으로 주행하는 예제는 `mission:=demo`다.

자율 노드는 `/auto/cmd_vel`로 `geometry_msgs/msg/TwistStamped`를 주기적으로 발행한다. JECS 현재 시각, `base_link` 기준 전진 속도 `linear.x`(m/s), 회전 속도 `angular.z`(rad/s)를 사용한다. `/cmd_vel`은 제어 노드 전용 출력이다. 자율 명령이 없거나 시간 제한을 넘기면 정지하고 수동 명령으로 자동 대체하지 않는다. 자율 모드에서는 팔 조작을 막는다.

## 로컬 빌드와 패드 시험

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

수동 조작 중 L1과 R1을 동시에 누르거나, 두 버튼 사이를 중립 없이 전환하거나, 입력이 0.25초 이상 끊기면 잠긴다. 두 버튼을 놓고 스틱을 중앙으로 돌린 뒤 다시 시작한다. 이 처리는 ROS 명령에만 적용된다. 물리 비상정지와 드라이버 자체 통신 시간 초과 처리는 실기체에서 별도로 검증해야 한다.

## 패키지와 토픽

| 패키지 | 역할 |
| --- | --- |
| [dolbat_interfaces](src/dolbat_interfaces/msg) | 좌우 선속도와 관절 속도 메시지 |
| [dolbat_autonomy](src/dolbat_autonomy) | 인식, 주행 계산, 구간별 미션, 합성 카메라 데모 |
| [dolbat_control](src/dolbat_control/dolbat_control) | 게임패드 매핑, 모드 전환, 차동 구동 계산 |
| [dolbat_hardware](src/dolbat_hardware/dolbat_hardware) | 모의 구동기와 Classical CAN 수신 도구 |
| [dolbat_bringup](src/dolbat_bringup) | 실행 파일, 장치 설정, 통합 테스트 |

```text
/cameras/* → station → JPEG → 브라우저
/joy 또는 /station/joy ─┐
/auto/cmd_vel ──────────┴─ controller → /control/mode
                             ├─ /cmd_vel → tracks → /tracks/command → /mock/tracks
                             └─ /arm/jog → mock_hardware → /mock/joint_states
```

`robot.launch.py`는 기본적으로 외부 `/joy`를 기다린다. JECS 직접 연결은 `joy:=true`, 노트북 조종석은 `remote:=true` 중 하나만 사용한다. 별도 입력 장치를 쓰면 현재 시각을 헤더에 넣은 Joy 메시지를 주기적으로 발행한다. 모의 출력은 궤도 명령과 관절 속도 적분값이며 실제 센서 피드백이 아니다.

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
