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

        self.cli = self.create_client(Speak, 'speak')

        # Block until the speak node is running and the service is available
        while not self.cli.wait_for_service(timeout_sec=1.0):
            self.get_logger().info('service not available, waiting again...')

        # Empty request object, reused for every call
        self.req = Speak.Request()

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

        # Ask the speak service to say what was heard, and wait for its answer
        response = self.send_request('I heard: "%s"' % msg.data)
        self.get_logger().info('I got: "%s"' % response)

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