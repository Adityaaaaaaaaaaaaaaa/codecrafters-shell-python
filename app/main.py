import sys
import os
import subprocess # run external programs


def main():
    
    while True:
        sys.stdout.write("$ ")
        
        command = input()
        
        # Split the command into parts to handle arguments
        command_parts = command.split()
        if not command_parts:
            continue
            
        base_command = command_parts[0]
        args = command_parts[1:]
        
        if command == "exit":
            break
        
        elif command.startswith("echo "):
            print(command[5:]) #print whatever the fuck is after echo<space>
            
        elif command == "pwd":
            print(os.getcwd())
            
        elif command.startswith("type "):
            type_command = command[5:].strip() #whatever the fuck is after type<space>

            builtins = ["echo", "exit", "type", "pwd"] # Check if the specific command is a built-in

            if type_command in builtins:
                print(f"{type_command} is a shell builtin")
            
            else:
                # PATH search logic
                path_env = os.environ.get("PATH", "")
                paths = path_env.split(os.pathsep)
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
            # Handle External Programs
            path_env = os.environ.get("PATH", "")
            paths = path_env.split(os.pathsep)
            found_executable = None

            for path in paths:
                full_path = os.path.join(path, base_command)
                if os.path.isfile(full_path) and os.access(full_path, os.X_OK):
                    found_executable = full_path
                    break
            
            if found_executable:
                # Run the external program with arguments
                # base_command is Arg #0, args are Arg #1, #2...
                subprocess.run([base_command] + args)
            else:
                print(f"{command}: command not found")


if __name__ == "__main__":
    main()