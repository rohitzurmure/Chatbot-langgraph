import streamlit as st
import requests
import json
from typing import Iterator

st.title("SAP Multi-Agent Chatbot (with Streaming)")

# Session state for chat history and thread
if "messages" not in st.session_state:
    st.session_state.messages = []
if "thread_id" not in st.session_state:
    st.session_state.thread_id = "user_session_1"

# Display chat history
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Chat input
if prompt := st.chat_input("Enter your SAP query (e.g., 'Generate ABAP code for customer report')"):
    # Add user message
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Streaming response
    with st.chat_message("assistant"):
        full_response = ""
        message_placeholder = st.empty()
        try:
            response = requests.post(
                "http://localhost:8000/chat_stream",
                json={"message": prompt, "thread_id": st.session_state.thread_id},
                stream=True
            )
            if response.status_code == 200:
                for line in response.iter_lines(decode_unicode=True):
                    if line:
                        if line.startswith("data: "):
                            chunk = line[6:].strip()  # Remove 'data: '
                            if chunk != "[Routing to agent...]" and not chunk.startswith("Error:") and not chunk.startswith("[Complete."):
                                message_placeholder.markdown(full_response + chunk)
                                full_response += chunk + " "
                st.session_state.messages.append({"role": "assistant", "content": full_response.strip()})
            else:
                st.error(f"Error: {response.status_code}")
                # Fallback to non-streaming
                fallback = requests.post("http://localhost:8000/chat", json={"message": prompt, "thread_id": st.session_state.thread_id})
                if fallback.status_code == 200:
                    data = fallback.json()
                    st.markdown(data["response"])
                    st.session_state.messages.append({"role": "assistant", "content": data["response"]})
        except requests.exceptions.ConnectionError:
            st.error("Backend not running. Start with 'uvicorn main:app --reload'")
