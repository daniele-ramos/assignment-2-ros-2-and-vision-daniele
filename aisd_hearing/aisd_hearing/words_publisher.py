#!/usr/bin/env python

from std_msgs.msg import String
from aisd_msgs.srv import Speak
import rclpy
from rclpy.node import Node
from std_msgs.msg import String, Bool

import wave
import struct

import sys
import glob
import os

import whisper

class WordsPublisher(Node):
    def __init__(self):
        super().__init__('words_publisher')
        self.publisher_ = self.create_publisher(String, 'words', 10)
        self.subscription = self.create_subscription(
            String,
            'recording',
            self.listener_callback,
            10)

        # Half-duplex: ignore recordings made while the robot was speaking
        self.robot_speaking = False
        self.speech_end_ns = 0
        self.create_subscription(Bool, 'robot_speaking', self.speaking_callback, 10)

        self.subscription  # prevent unused variable warning

        self.model = whisper.load_model("base")

    def speaking_callback(self, msg):
        self.robot_speaking = msg.data
        if not msg.data:
            # Remember when the robot stopped talking
            self.speech_end_ns = self.get_clock().now().nanoseconds

    def listener_callback(self, msg):
        # Ignore recordings made while the robot was speaking
        # The file name is the time the recording started (in nanoseconds)
        start_ns = int(os.path.basename(msg.data).split('.')[0])
        
        # If the robot was speaking or if the start time of recording is before the end time of robot speech, ignore the recording
        if self.robot_speaking or start_ns < self.speech_end_ns: 
            self.get_logger().info('Skipping (robot was speaking): "%s"' % msg.data)
            return

        # Called every time recording_publisher publishes a new .wav path
        self.get_logger().info('whisper is analysing: "%s"' % msg.data)
        audio_file = wave.open(msg.data)
        fs = audio_file.getframerate()
        #audio_string = audio_file.readframes(-1)               # Not needed by Whisper, which reads the file itself
        audio_file.close()
        #audio = [struct.unpack("<h", audio_string[i:i+2])[0]   # Not needed by Whisper, which reads the file itself
        #         for i in range(0, len(audio_string), 2)]      # Not needed by Whisper, which reads the file itself

        # Transcribe the file with Whisper and publish the text
        text = String()
        text.data = self.mystt(fs, msg.data)                    # speech -> text with Whisper
        self.get_logger().info('I heard: "%s"' % text.data)

        # Skip empty results (only noise was recorded), so the robot doesn't speak for nothing
        if not text.data:
            self.get_logger().info('Empty result, skipping...')
            return
        self.publisher_.publish(text)                           # send the words on the 'words' topic

    def mystt(self,fs, audio):
        transcription = self.model.transcribe(audio,fp16=False, language='English')
        self.get_logger().info('transcribe_result is: "%s"' % transcription['text'])
        return transcription['text'].strip()

def main(args=None):
    # Initialize the ROS 2 communication layer
    rclpy.init(args=args)

    # Create the WordsPublisher node
    words_publisher = WordsPublisher()

    # Keep the node running and processing incoming recordings until Ctrl+C
    rclpy.spin(words_publisher)

    # Destroy the node explicitly
    # (optional - otherwise it will be done automatically
    # when the garbage collector destroys the node object)
    words_publisher.destroy_node()

    # Shut down the ROS 2 communication layer
    rclpy.shutdown()
if __name__ == "__main__":
    main()
