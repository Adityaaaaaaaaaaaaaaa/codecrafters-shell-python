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
        
        builtins = ["echo", "exit", "type", "pwd", "cd"] 

        if base_command == "exit":
            break
        
        elif base_command == "echo":
            print(" ".join(args))
            
        elif base_command == "pwd":
            print(os.getcwd())

        elif base_command == "cd":
            if args:
                path = args[0]
                # Expand ~ to the user's home directory (useful for later stages)
                if path == "~":
                    path = os.path.expanduser("~")
                
                if os.path.isdir(path):
                    os.chdir(path)
                else:
                    print(f"cd: {path}: No such file or directory")
            else:
                # Standard behavior: cd with no args usually goes home
                os.chdir(os.path.expanduser("~"))
            
        elif base_command == "type":
            if not args:
                continue
            type_command = args[0]

            if type_command in builtins:
                print(f"{type_command} is a shell builtin")
            
            else:
                # PATH search logic
                path_env = os.environ.get("PATH", "")
                paths = path_env.split(os.pathsep)
                found = False

                for path in paths:
                    full_path = os.path.join(path, type_command)
                    # Check for file or file.exe
                    for ext in ["", ".exe"]:
                        actual_path = full_path + ext
                        if os.path.isfile(actual_path) and os.access(actual_path, os.X_OK):
                            print(f"{type_command} is {actual_path}")
                            found = True
                            break
                    if found: break
                
                if not found:
                    print(f"{type_command}: not found")
        else:
            # Handle External Programs
            path_env = os.environ.get("PATH", "")
            paths = path_env.split(os.pathsep)
            found_executable = None

            for path in paths:
                full_path = os.path.join(path, base_command)
                for ext in ["", ".exe", ".bat", ".cmd"]:
                    actual_path = full_path + ext
                    if os.path.isfile(actual_path) and os.access(actual_path, os.X_OK):
                        found_executable = actual_path
                        break
                if found_executable: break
            
            if found_executable:
                # FIX: Use base_command for Arg #0, but use found_executable for the 'executable' path
                subprocess.run([base_command] + args, executable=found_executable)
            else:
                print(f"{base_command}: command not found")

if __name__ == "__main__":
    main()