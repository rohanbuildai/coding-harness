
from agent import agent_loop
from skills import render_skill


def handle_input(line, messages, base_url, api_key, model, skills):
    """Handle normal messages and slash commands."""

    line = line.strip()

    if not line:
        return True

    if line.startswith("/"):

        command, _, arguments = line.partition(" ")
        skill_name = command[1:]
        arguments = arguments.strip()

        if command == "/exit":
            return False

        elif command == "/clear":
            del messages[1:]
            print("Conversation cleared.")
            return True

        elif command == "/help":

            print("Commands: /help, /clear, /exit")

            if skills:
                print("\nSkills:")

                for name, skill in skills.items():
                    print("  /{} - {}".format(
                        name,
                        skill["description"]
                    ))

            return True

        elif skill_name in skills:

            line = render_skill(
                skills[skill_name],
                arguments
            )

        else:
            print("Unknown command: {}".format(command))
            return True

    messages.append({
        "role": "user",
        "content": line
    })

    answer = agent_loop(
        messages,
        base_url,
        api_key,
        model
    )

    if answer:
        print(answer)

    return True
