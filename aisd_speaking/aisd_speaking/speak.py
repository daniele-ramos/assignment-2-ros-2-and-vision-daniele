import io
from gtts import gTTS                     # Google Text-to-Speech: text -> mp3 audio
from pydub import AudioSegment            # loads and handles audio files
from pydub.playback import play           # plays audio on the speakers
from aisd_msgs.srv import Speak           # custom service: request.words -> response.response

import rclpy
from rclpy.node import Node

class SpeakServer(Node):
    """Service node: receives text and speaks it out loud."""

    def __init__(self):
        super().__init__('speak_server')
        # Create the 'speak' service; every request calls speak_callback
        self.srv = self.create_service(Speak, 'speak', self.speak_callback)

    def speak_callback(self, request, response):
        self.get_logger().info('Speaking: "%s"' % request.words)
        # In-memory file, so the audio never has to be saved to disk
        with io.BytesIO() as f:
            # Convert the requested text to English speech and write the mp3 into f
            gTTS(text=request.words, lang='en').write_to_fp(f)
            self.get_logger().info('Audio generated, playing...')
            # Go back to the start of the buffer so it can be read
            f.seek(0)
            # Load the mp3 data as an audio segment (uses ffmpeg)
            song = AudioSegment.from_file(f, format="mp3")
            # Play it on the speakers; blocks until playback ends
            play(song)
            self.get_logger().info('Done')
            # Tell the client the words were spoken
            response.response = "OK"
            return response



def main(args=None):
    # Initialize the ROS 2 communication layer
    rclpy.init(args=args)

    # Create the SpeakServer node
    speak_server = SpeakServer()

    # Keep the node running and answering requests until Ctrl+C
    rclpy.spin(speak_server)

    # Destroy the node and shut down ROS 2
    speak_server.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()