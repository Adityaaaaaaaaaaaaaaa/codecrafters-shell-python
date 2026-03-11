import sys
import os
import subprocess # run external programs
import shlex


def main():
    
    while True:
        sys.stdout.write("$ ")
        
        command = input()
        
        # Split the command into parts to handle arguments
        #command_parts = command.split()
        
        # 2. Use shlex.split instead of command.split()
        # This preserves spaces inside ' ' and ignores empty quotes ''
        try:
            command_parts = shlex.split(command)
        except ValueError as e:
            print(f"shell: {e}")
            continue

        if not command_parts:
            continue
            
        base_command = command_parts[0]
        args = command_parts[1:]
        
        builtins = ["echo", "exit", "type", "pwd", "cd"] 

        redirect_file = None
        if ">" in args or "1>" in args:
            # Find which operator was used
            op = ">" if ">" in args else "1>"
            idx = args.index(op)
            
            # The file path is the argument after the operator
            redirect_file = args[idx + 1]
            
            # Remove the operator and filename from the actual arguments
            args = args[:idx] + args[idx + 2:]

        # Setup the output target (either a file or the standard screen)
        out_target = sys.stdout
        f = None
        
        if redirect_file:
            # Create directories if they don't exist (e.g. /tmp/foo/bar.txt)
            if os.path.dirname(redirect_file):
                os.makedirs(os.path.dirname(redirect_file), exist_ok=True)
            # Open the file for writing ('w' overwrites)
            f = open(redirect_file, "w")
            out_target = f

        if base_command == "exit":
            if f: f.close() # Clean up before exit
            break
        
        elif base_command == "echo":
            print(" ".join(args), file=out_target)
            
        elif base_command == "pwd":
            print(os.getcwd(), file=out_target)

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
                if f: f.close()
                continue
            type_command = args[0]

            if type_command in builtins:
                print(f"{type_command} is a shell builtin", file=out_target)
            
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
                            print(f"{type_command} is {actual_path}", file=out_target)
                            found = True
                            break
                    if found: break
                
                if not found:
                    print(f"{type_command}: not found", file=out_target)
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
                # 4. shlex gave us the args correctly parsed even with spaces
                # Pass out_target to stdout to handle redirection
                subprocess.run([base_command] + args, executable=found_executable, stdout=out_target)
            else:
                print(f"{base_command}: command not found")

        # Always close the file if we opened one for this command
        if f:
            f.close()

if __name__ == "__main__":
    main()