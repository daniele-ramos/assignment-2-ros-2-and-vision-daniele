#!/usr/bin/env python

from std_msgs.msg import String        # message type of the 'words' topic
from aisd_msgs.srv import Speak        # custom service: request.words -> response.response
import rclpy 
from rclpy.node import Node


class SpeakClient(Node):
    """Receives the words heard (from words_publisher) and asks the
    'speak' service (aisd_speaking) to say them out loud."""

    def __init__(self):
        super().__init__('speak_client')

        # echo=True: repeat what was heard (Assignment 3 behaviour)
        # echo=False: stay quiet and let ollama_responder answer instead
        self.declare_parameter('echo', False)
        self.echo = self.get_parameter('echo').value

        self.cli = self.create_client(Speak, 'speak')

        # Block until the speak node is running and the service is available
        while not self.cli.wait_for_service(timeout_sec=1.0):
            self.get_logger().info('service not available, waiting again...')

        # Subscribe to the text published by words_publisher
        self.subscription = self.create_subscription(
            String,
            'words',
            self.listener_callback,
            10)
        self.subscription  # prevent unused variable warning

    def listener_callback(self, msg):
        # Called every time Whisper publishes a new sentence on 'words'
        self.get_logger().info('I heard: "%s"' % msg.data)

        # In Ollama mode, don't repeat the question out loud
        if not self.echo:
            return

        # Build a new request with the text to speak
        req = Speak.Request()
        req.words = 'I heard: "%s"' % msg.data

        # Send the request without blocking; response_callback runs when the answer arrives
        future = self.cli.call_async(req)
        future.add_done_callback(self.response_callback)

    def response_callback(self, future):
        # Called when the speak service finishes speaking and replies
        self.get_logger().info('I got: "%s"' % future.result().response)

    def send_request(self, text):
        # Put the text in the request's 'words' field
        self.req.words = text

        # Call the service without blocking the node... (asynchronously)
        self.future = self.cli.call_async(self.req)

        # ...then keep processing until the service sends its response
        rclpy.spin_until_future_complete(self, self.future)

        # The response returned by the speak node (response.response = "OK")
        return self.future.result()


def main(args=None):
    # Initialize the ROS 2 communication layer
    rclpy.init(args=args)

    # Create the SpeakClient node (waits here until the speak service exists)
    speak_client = SpeakClient()

    # Keep the node running and handling new words until Ctrl+C
    rclpy.spin(speak_client)

    # Destroy the node and shut down ROS 2
    speak_client.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    # Run main() only when this file is executed directly
    main()