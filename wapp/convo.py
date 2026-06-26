import os
import traceback

from wapp.wapp_agent import WAppAgent
from datetime import datetime
import requests
from flask import Flask, json, jsonify, request
from queue import Queue, Empty
import asyncio

class Convo:
    def __init__(self, agent, user_id):
        self.agent = agent
        self.user_id = user_id
        self.user_name = None
    
    async def send_message(self, content):
        user = self.user_id
        if user == '5218114142626':
            user = '528114142626'
        await self.agent.send_message(user, content)
    
    async def wait_for_message(self):
        msg = await self.agent.wait_for_message(self.user_id)
        msg = ConvoMessage(msg)
        return msg

    async def prompt(self, prompt):
        await self.send_message(prompt)
        return await self.wait_for_message()

    @staticmethod
    async def setup_agent(agent, handler):
        convos = set()
        def conversation_done(convo):
            print(f"Conversation with {convo.user_id} done.")
            convos.remove(convo)
            del convo.agent.messages[convo.user_id]

        agent.start_listening()
        while True:
            for sender in list(agent.messages.keys()):
                if not any(convo.user_id == sender for convo in convos):
                    convo = Convo(agent, sender)
                    convos.add(convo)
                    task = asyncio.create_task(handler(convo))
                    task.add_done_callback(lambda t: conversation_done(convo))

            await asyncio.sleep(1)

class ConvoMessage:
    def __init__(self, msg_dict):
        self.msg = msg_dict
    
    @property
    def timestamp(self):
        return int(self.msg.get('timestamp', 0))

    @property
    def text(self):
        text = (self.msg.get('text', {}).get('body')
                or self.msg.get('interactive', {}).get('list_reply', {}).get('title')
                or self.msg.get('interactive', {}).get('button_reply', {}).get('title'))
        return text

if __name__ == "__main__":
    async def handle_conversation(convo: Convo):
        user_id = convo.user_id
        print(f"New conversation with {user_id}")

        # Start the conversation loop
        while True:
            try:
                msg = await convo.wait_for_message()
                reverse = msg.text[::-1]
                await convo.send_message(f"You said: {msg.text}\nReversed: {reverse}")
            except Exception as e:
                traceback.print_exc()
                print(e)

    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'wapp.json'), 'r') as f:
        config = json.load(f)
    
    # Create a WAppAgent object
    agent = WAppAgent(
        config['url'],
        config['token'],
        config['challenge'],
        config['phone']
    )
    asyncio.run(Convo.setup_agent(agent, handle_conversation))
