import threading
import requests                         # HTTP client to talk to the local Ollama server

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from aisd_msgs.srv import Speak
from std_msgs.msg import String, Bool

OLLAMA_URL = 'http://localhost:11434/api/generate'
SYSTEM_PROMPT = ('You are a friendly robot. Answer in one short sentences, '
                 'in plain English, with no lists or symbols, because your answer will be spoken out loud.')


class OllamaResponder(Node):
    """Subscribes to the words heard, asks a local Ollama model for an answer,
    publishes it on 'answer' and asks the 'speak' service to say it."""

    def __init__(self):
        super().__init__('ollama_responder')

        # Model name is a ROS 2 parameter: change it with --ros-args -p model:=<name>
        self.declare_parameter('model', 'qwen2.5:0.5b')
        self.model = self.get_parameter('model').value

        # Client for the speak service (aisd_speaking)
        self.cli = self.create_client(Speak, 'speak')
        while not self.cli.wait_for_service(timeout_sec=1.0):
            self.get_logger().info('speak service not available, waiting...')

        # Input: text from Whisper. Output: the model's answer
        self.subscription = self.create_subscription(String, 'words', self.listener_callback, 10)
        self.answer_pub = self.create_publisher(String, 'answer', 10)

        # Tells words_publisher when the robot is talking, so it can drop its own voice
        self.speaking_pub = self.create_publisher(Bool, 'robot_speaking', 10)

        # True while the model is thinking or the robot is speaking
        self.busy = False
        self.get_logger().info('Using Ollama model: %s' % self.model)

    def listener_callback(self, msg):
        # Words that arrive while we are busy are dropped, so questions don't pile up
        # and the robot doesn't answer what it hears while it is talking
        if self.busy:
            self.get_logger().info('Busy, ignoring: "%s"' % msg.data)
            return
        self.busy = True
        # Tell words_publisher the robot is busy (thinking and then speaking),
        # so it drops any recording made from now on, including the robot's own voice
        self.speaking_pub.publish(Bool(data=True))

        # The model takes a few seconds, so ask it in a background thread
        # instead of blocking the node
        threading.Thread(target=self.think, args=(msg.data,), daemon=True).start()

    def think(self, question):
        self.get_logger().info('Asking %s: "%s"' % (self.model, question))
        try:
            reply = requests.post(OLLAMA_URL, json={
                'model': self.model,
                'system': SYSTEM_PROMPT,
                'prompt': question,
                'stream': False,                      # wait for the full answer
                'options': {'num_predict': 60},       # keep answers short
            }, timeout=60)
            reply.raise_for_status()
            answer = reply.json()['response'].strip()
        except Exception as e:
            self.get_logger().error('Ollama request failed: %s' % e)
            answer = 'Sorry, I could not think of an answer.'

        self.get_logger().info('Answer: "%s"' % answer)
        self.answer_pub.publish(String(data=answer))

        # Ask the speak service to say the answer, without blocking
        req = Speak.Request()
        req.words = answer
        future = self.cli.call_async(req)
        future.add_done_callback(self.done_speaking)

    def done_speaking(self, future):
        # The speak service replies only after playback ends.
        # Wait a moment for the room echo to fade, then listen again.
        threading.Timer(0.5, self.release).start()

    def release(self):
        self.busy = False
        # The robot finished speaking: words_publisher can accept new recordings again
        self.speaking_pub.publish(Bool(data=False)) 
        self.get_logger().info('Ready for the next question')


def main(args=None):
    rclpy.init(args=args)
    ollama_responder = OllamaResponder()
    rclpy.spin(ollama_responder)
    ollama_responder.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()