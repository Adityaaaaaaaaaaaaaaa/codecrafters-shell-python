import sys


def main():
    
    while True:
        sys.stdout.write("$ ")
        
        command = input()
        
        if command == "exit":
            break
        
        elif command.startswith("echo "):
            print(command[5:]) #print whatever the fuck is after echo<space>
        elif command.startswith("type "):
            type_command = command[5:].strip() #whatever the fuck is after type<space>

            builtins = ["echo", "exit", "type"] # Check if the specific command is a built-in

            if type_command in builtins:
                print(f"{type_command} is a shell builtin")
            else:
                print(f"{type_command}: not found")
        else:
            print(f"{command}: command not found")


if __name__ == "__main__":
    main()
