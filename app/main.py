import sys
import os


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

            builtins = ["echo", "exit", "type"]

            if type_command in builtins:
                print(f"{type_command} is a shell builtin")
            else:
                # Get the PATH environment variable and split it by ':'
                path_env = os.environ.get("PATH", "")
                paths = path_env.split(":")
                found = False

                for path in paths:
                    full_path = os.path.join(path, type_command)
                    # Check if file exists and is executable
                    if os.path.isfile(full_path) and os.access(full_path, os.X_OK):
                        print(f"{type_command} is {full_path}")
                        found = True
                        break
                
                if not found:
                    print(f"{type_command}: not found")
        else:
            print(f"{command}: command not found")


if __name__ == "__main__":
    main()