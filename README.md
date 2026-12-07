# CST8504 – ROS 2 Assignments 2 and 3

ROS 2 Humble packages for an iRobot Create 3 (or turtlesim): the robot follows your hand with a camera (Assignment 2), and listens and talks back with Whisper, gTTS and, as a bonus, a local Ollama language model (Assignment 3).

## Packages

| Package | Nodes | Assignment |
|---|---|---|
| `aisd_msgs` | – (custom `Hand.msg` and `Speak.srv`) | 2 and 3 |
| `aisd_vision` | `image_publisher`, `hands` | 2 |
| `aisd_motion` | `move` | 2 |
| `aisd_hearing` | `recording_publisher`, `words_publisher`, `speak_client`, `ollama_responder` | 3 |
| `aisd_speaking` | `speak` | 3 |

## Build

```bash
mkdir -p ~/ros2_ws/src
cd ~/ros2_ws/src
git clone git@github.com:daniele-ramos/assignment-2-ros-2-and-vision-daniele.git
cd ~/ros2_ws
rosdep install -i --from-path src --rosdistro humble -y
colcon build
source install/local_setup.bash
```

Run `source ~/ros2_ws/install/local_setup.bash` in every new terminal.

---

## Assignment 2 – ROS 2 and Vision

The camera image is used to find your hand with MediaPipe, and the position of your index finger and pinky drives the robot.

### Data flow

```
camera → image_publisher → /video_frames → hands → /cmd_hand → move → /cmd_vel → turtlesim / Create 3
```

| Node | Subscribes | Publishes |
|---|---|---|
| `image_publisher` | – | `/video_frames` (`sensor_msgs/Image`, 10 Hz) |
| `hands` | `/video_frames` | `/cmd_hand` (`aisd_msgs/Hand`: x of index finger and pinky) |
| `move` | `/cmd_hand` | `/cmd_vel` (`geometry_msgs/Twist`) |

### Extra Python dependencies

```bash
pip install "numpy<2" "opencv-contrib-python<4.11" "mediapipe==0.10.14"
```

### Run

Each command in its own terminal:

```bash
ros2 run turtlesim turtlesim_node --ros-args --remap /turtle1/cmd_vel:=cmd_vel   # simulation only
ros2 run aisd_vision image_publisher
ros2 run aisd_motion move
ros2 run aisd_vision hands
```

With the Create 3, connect the laptop to the robot with the network cable and skip turtlesim.

### Controls

- Index finger on the right of the image → turn right in place
- Index finger on the left of the image → turn left in place
- Index finger centred and to the right of the pinky → move forward ("come")
- Otherwise → stop ("stay")

---

## Assignment 3 – ROS 2 Hearing

The robot records what you say, transcribes it with Whisper and speaks back with gTTS.

### Data flow

```
microphone → recording_publisher → /recording → words_publisher → /words → speak_client → speak service → speak → speaker
```

| Node | Package | Subscribes | Publishes | Service |
|---|---|---|---|---|
| `recording_publisher` | `aisd_hearing` | – | `/recording` (path of each `.wav`) | – |
| `words_publisher` | `aisd_hearing` | `/recording`, `/robot_speaking` | `/words` (text heard) | – |
| `speak_client` | `aisd_hearing` | `/words` | `/robot_speaking` | client of `speak` |
| `speak` | `aisd_speaking` | – | – | server of `speak` (`aisd_msgs/Speak`) |

### Extra dependencies

```bash
sudo apt install python-is-python3 python3-pip alsa-utils ffmpeg python3-dev portaudio19-dev
pip install -U openai-whisper pydub gtts pyaudio
```

After `pip install`, check the versions that ROS 2 Humble on Ubuntu 22.04 needs:

```bash
pip install "numpy<2" "coverage>=7.4"
pip uninstall -y setuptools          # back to Ubuntu's setuptools 59.6, which colcon needs
python3 -c "import whisper, pyaudio; print('ok', pyaudio.__version__)"   # pyaudio 0.2.14 or newer
```

Create the folder for the recordings (again after deleting `install/`):

```bash
mkdir -p ~/ros2_ws/install/aisd_hearing/share/aisd_hearing/recordings
```

If the microphone is not the default sound card, make it the default once (the card name comes from `arecord -l`):

```bash
printf 'defaults.pcm.card PCH\ndefaults.ctl.card PCH\n' > ~/.asoundrc
```

### Run

Start `speak` first, then the others:

```bash
ros2 run aisd_speaking speak &
ros2 run aisd_hearing speak_client &
ros2 run aisd_hearing words_publisher &
ros2 run aisd_hearing recording_publisher &
```

Say a sentence and wait: the laptop answers "I heard: …". Use `jobs` and `kill %N` to stop the background nodes.

To list the microphones, or to pick one by number:

```bash
ros2 run aisd_hearing recording_publisher -1
ros2 run aisd_hearing recording_publisher <device_number>
```

### Bonus – Let the robot answer with Ollama

`ollama_responder` sends the words heard to a local Ollama model and speaks the model's answer.

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen2.5:0.5b
curl http://localhost:11434          # "Ollama is running"
```

Run the five nodes, with `speak_client` silent so only the answer is spoken:

```bash
ros2 run aisd_speaking speak &
ros2 run aisd_hearing speak_client --ros-args -p echo:=false &
ros2 run aisd_hearing ollama_responder &
ros2 run aisd_hearing words_publisher &
ros2 run aisd_hearing recording_publisher &
```

Choose another model with a ROS 2 parameter:

```bash
ros2 run aisd_hearing ollama_responder --ros-args -p model:=llama3.2:1b
```

| Node | Subscribes | Publishes | Service |
|---|---|---|---|
| `ollama_responder` | `/words` | `/answer` (model reply), `/robot_speaking` | client of `speak` |

The model is asked over HTTP in a background thread, so the node keeps running while it waits. Words that arrive while it is thinking or speaking are ignored.

### Half-duplex: the robot never answers its own voice

The microphone can pick up the robot's own speech, which would make it repeat itself in a loop. To avoid this, the node that makes the robot speak (`speak_client` in echo mode, `ollama_responder` in bonus mode) publishes `/robot_speaking`:

- `True` before the robot speaks
- `False` 0.5 s after the `speak` service replies (it replies only when playback ends)

`words_publisher` drops any recording made while the robot is busy, or that started before the robot finished speaking. A recording's file name is the time it started, in nanoseconds, so the two times can be compared before Whisper runs.

## Parameters

| Node | Parameter | Default | Meaning |
|---|---|---|---|
| `speak_client` | `echo` | `true` | `true`: repeat what was heard. `false`: stay quiet (bonus mode) |
| `ollama_responder` | `model` | `qwen2.5:0.5b` | Ollama model used to answer |
