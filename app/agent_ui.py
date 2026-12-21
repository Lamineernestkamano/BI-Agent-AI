def append_chat_history(history, message, limit=12):
    updated = list(history)
    updated.append(message)
    return updated[-limit:]


def format_tool_calls(tool_calls):
    if not tool_calls:
        return "Aucun outil utilisé."
    names = [call["tool"] for call in tool_calls]
    return "Outils utilisés : " + ", ".join(names)
