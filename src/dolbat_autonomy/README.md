# 돌밭 자율주행 개발

기존 제어 노드가 수동·자율 전환을 담당한다. 이 패키지는 자율 모드에서만 영상을 읽고 `/auto/cmd_vel`에 명령을 보낸다. 실기체의 다섯 미션은 개발용 골격이며 움직이는 예제는 합성 영상용 `demo` 하나다.

## 장비 없이 첫 실행

워크스페이스 루트에서 빌드한다. 새 터미널마다 `source install/setup.bash`를 실행한다.

```bash
# 터미널 1
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
source install/setup.bash
ros2 launch dolbat_bringup robot.launch.py autonomy:=true mission:=demo
```

```bash
# 터미널 2
source install/setup.bash
ros2 run dolbat_autonomy demo_camera
```

```bash
# 터미널 3
source install/setup.bash
ros2 service call /control/set_auto std_srvs/srv/SetBool "{data: true}"
ros2 topic echo /mock/tracks
```

`demo_camera`가 `/auto/demo/image`에 좌우로 움직이는 흰 줄을 발행한다. 두 궤도 속도가 번갈아 높아지는지 확인한다. 터미널 2에서 Ctrl+C를 누르면 영상이 만료되고 두 속도가 0이 된다. `ros2 topic echo /auto/status`로 상태를 확인할 수 있다.

## 미션 개발 위치

| 파일 | 역할 |
| --- | --- |
| [mission_manager.py](dolbat_autonomy/mission_manager.py) | 모드 확인, 입력 유효성 검사, 미션 실행, 상태와 속도 발행 |
| [perception/](dolbat_autonomy/perception) | 영상 구독, 깊이 단위 변환, 영상 처리 함수 |
| [navigation/velocity.py](dolbat_autonomy/navigation/velocity.py) | 전진 속도와 회전 속도, 상한 적용 |
| [missions/demo.py](dolbat_autonomy/missions/demo.py) | 영상 입력에서 속도 출력까지의 실행 예제 |
| [missions/](dolbat_autonomy/missions) | `spring.py`, `summer.py`, `autumn.py`, `winter.py`, `following.py` |
| [config/autonomy.yaml](config/autonomy.yaml) | 기체별 토픽, 입력 만료 시간, 속도 제한 |
| [test/test_pipeline.py](test/test_pipeline.py) | ROS 그래프 없이 실행하는 인식·주행 단위 테스트 |

1. 담당 미션의 `inputs`에 필요한 센서 이름을 지정한다. 현재 배치는 임시값이다. 실제 구독은 자율 모드에서 해당 미션이 요구하는 토픽에만 생긴다.
2. `step(frames)`에서 `frames['d455'].pixels`처럼 읽는다. 이미지 배열은 읽기 전용이다. 인식 함수는 `perception/`, 속도 계산은 `navigation/`에 분리한다.
3. `Velocity(linear_mps, angular_rps)`를 반환한다. 양수는 각각 전진과 좌회전이다. 정지 명령은 `Velocity()`, 미구현 상태는 `None`이다. `/cmd_vel`이나 CAN에 직접 쓰지 않는다.
4. 상태가 필요한 미션은 클래스 인스턴스에 보관한다. 모드 변경, 입력 만료 또는 오류 시 인스턴스를 버린다. 같은 프레임으로 여러 번 호출될 수 있으므로 프레임별 연산은 `stamp_ns`를 확인한다. 새 미션은 [MISSIONS](dolbat_autonomy/missions/__init__.py)에 등록한다.

## 설정과 전환

기존 원격 조종석과 함께 사용하려면 `ros2 launch dolbat_bringup robot.launch.py remote:=true autonomy:=true mission:=spring`으로 실행하고 카메라는 별도 실행한다. 이미 제어 노드가 실행 중이라면 `ros2 launch dolbat_autonomy autonomy.launch.py mission:=spring`으로 관리자를 따로 시작할 수 있다. 관리자와 별도 자율 명령 발행기를 중복 실행하지 않는다.

미션은 수동 모드에서 변경한다. 다음 예시는 수동으로 복귀한 후 여름 구간을 선택한다. 선택만으로 주행이 시작되지 않는다.

```bash
ros2 service call /control/set_auto std_srvs/srv/SetBool "{data: false}"
ros2 param set /mission_manager mission summer
ros2 topic echo /auto/status
```

기본값은 `idle`이다. `manual`과 `offline`에서는 명령을 발행하지 않는다. 자율 모드에서 필수 영상 대기(`waiting`), 만료(`stale`), 카메라 간 시각 차이 초과(`unsynced`), 미구현(`unimplemented`), 오류(`error`) 시 속도는 0이다. 정상 실행은 `running`이다.

- `d455`, `d435i`, `left`, `right`는 BGR 8비트 컬러다. `d455_depth`, `d435i_depth`는 미터 단위의 float32 배열이다. 16UC1은 mm로, 32FC1은 m로 가정하고 무효값은 NaN으로 변환한다.
- 기본 깊이 토픽은 컬러 영상에 정렬되어 있지 않다. 같은 픽셀 좌표를 사용하려면 카메라 드라이버에서 정렬을 켜고 해당 토픽으로 설정한다.
- 기본 20 Hz, 프레임 허용 나이 0.25초, 카메라 간 허용 시각 차이 0.10초, 속도 상한 0.20 m/s 및 0.60 rad/s는 모의 시험값이다. 설정을 복사해 `autonomy_config:="$PWD/local/autonomy.yaml"`로 지정할 수 있다.

```bash
mkdir -p local
cp --update=none src/dolbat_autonomy/config/autonomy.yaml local/autonomy.yaml
colcon test --packages-select dolbat_autonomy dolbat_bringup --return-code-on-test-failure
colcon test-result --verbose
```
