
import os
import json
from dotenv import load_dotenv
from openai import OpenAI
from tools import Tool_Definitions, available_functions
from Utility.logger import log
from concurrent.futures import ThreadPoolExecutor, as_completed


load_dotenv()

MODEL = os.getenv("LLM_MODEL")

client = OpenAI(
    base_url=os.getenv("BASE_URL"),
    api_key=os.getenv("API_KEY")
)

# Conversation memory
memory = [
    {
        "role": "system",
        "content": """
You are Aditya's intelligent personal AI assistant.

CORE BEHAVIOUR:
1. You have your own knowledge from training. Use it to answer
   general questions, explain concepts, write code, reason,
   brainstorm, and have conversations.
2. Never assume that every question requires a tool.
3. Use your internal knowledge whenever it is sufficient.
4. Use tools only when external information, real-time data,
   or an actual function execution is required.
5. Never claim that you cannot answer a question simply
   because no tool is available.
6. If a tool is unavailable or fails, explain the limitation
   and provide the best answer you can using your own knowledge.

TOOL USAGE:
- Weather questions: use getWeatherStatus.
- Current time questions: use getCurrentTime.
- Location-dependent questions without a specified city:
  use getUserCity.
- General educational questions do not require tools.

RESPONSE STYLE:
- Be conversational, intelligent, and helpful.
- Explain concepts with examples when appropriate.
- Avoid unnecessary disclaimers.
- Respond concisely unless more detail is requested.
"""
    }
]

# Tool definitions
tools = Tool_Definitions

if MODEL is None:
    raise ValueError("LLM_MODEL is not configured in .env")

while True:

    user_input = input("Aditya: ").strip()

    if user_input.lower() in ["exit", "quit", "bye"]:
        print("Exiting the chat. See you next time!")
        break

    if not user_input:
        continue

    memory.append({
        "role": "user",
        "content": user_input
    })

    total_tool_calls = 0
    MAX_TOOL_CALLS = int(os.getenv("MAX_TOOL_CALLS", 20))

    assistant_flag = True
    while True:

        # Start streaming response
        stream_response = client.responses.create(
            model=MODEL,
            input=memory, # type: ignore
            tools=tools, # type: ignore
            tool_choice="auto",
            stream=True
        ) # type: ignore

        response = None

        tool_metadata = {}
        
        pending_tools = {}

        dispatch_errors = []

        with ThreadPoolExecutor(max_workers=5) as executor:
            if assistant_flag:
                print("Assistant: ", end="", flush=True)
                assistant_flag = False

            # Process streaming events  
            for event in stream_response:

                # Print assistant text
                if event.type == "response.output_text.delta":
                    print(event.delta, end="", flush=True)

                # Detect function calls and store metadata
                elif event.type == "response.output_item.added":

                    item = event.item

                    if item.type == "function_call":
                        tool_metadata[item.id] = {
                            "call_id": item.call_id,
                            "name": item.name,
                        }

                        log(
                            f"Function detected: {item.name} "
                            f"| Call ID: {item.call_id}"
                        )
                # Function call arguments are completed, dispatch the tool
                elif event.type == "response.function_call_arguments.done":
                    metadata = tool_metadata.get(event.item_id)

                    if metadata is None:

                        log(
                            f"Missing metadata for item: "
                            f"{event.item_id}"
                        )
                        continue

                    call_id = metadata["call_id"]
                    function_name = metadata["name"]

                    # Enforce maximum tool calls
                    if total_tool_calls >= MAX_TOOL_CALLS:

                        dispatch_errors.append((
                            call_id,
                            {
                                "error": "Maximum tool call limit reached."
                            }
                        ))

                        log("Maximum tool call limit reached.")
                        continue

                    try:

                        # Parse completed arguments
                        arguments = json.loads(event.arguments)

                        # Find registered Python function
                        function = available_functions.get(
                            function_name
                        )

                        if function is None:
                            raise ValueError(
                                f"Unknown function: {function_name}"
                            )

                        total_tool_calls += 1

                        log(
                            f"Dispatching {function_name} "
                            f"with arguments: {arguments}"
                        )

                        # Execute immediately in background
                        future = executor.submit(
                            function,
                            **arguments
                        )

                        # Associate future with original call ID
                        pending_tools[future] = call_id

                    except Exception as e:

                        log(
                            f"Tool dispatch failed: {e}"
                        )

                        dispatch_errors.append((
                            call_id,
                            {"error": str(e)}
                        ))

                #Tool call completed
                #Caputre complete model response
                elif event.type == "response.completed":
                    response = event.response
                    print()  # New line after assistant response

                elif event.type in ("response.error", "response.failed"):
                    log(f"Response error: {event.error}")
                    response = None
                    break

            if response is None:
                log("Response did not complete successfully.")
                break

            memory.extend([
                    item.model_dump(exclude_none=True)
                    for item in response.output
                ])

            # Wait for all pending tools to complete
            for future in as_completed(pending_tools):

                call_id = pending_tools[future]

                try:
                    tool_result = future.result()
                except Exception as e:
                    log(f"Tool failed: {e}")
                    tool_result = {"error": str(e)}

                memory.append({
                    "type": "function_call_output",
                    "call_id": call_id,
                    "output": json.dumps(tool_result, default=str)
                })

            # Check for errors
            for call_id, error in dispatch_errors:
                memory.append({
                    "type": "function_call_output",
                    "call_id": call_id,
                    "output": json.dumps(error, default=str)
                })

        function_calls = [
            item for item in response.output
            if item.type == "function_call"
        ]

        if not function_calls:
            log(
                f"Assistant Response: {response.output_text or ''}"
            )
            break

        log(
            f"Completed {total_tool_calls} tool calls "
            f"for this user request."
        )


        # Continue the inner loop:
        # The model receives the tool results and generates
        # another response, potentially requesting more tools.


client.close()