import sys
import os
import subprocess # run external programs
import shlex
import readline # Added for Tab Autocompletion

def main():
    
    # --- Autocompletion Setup ---
    builtins_list = ["echo", "exit", "type", "pwd", "cd"]

    def completer(text, state):
        line = readline.get_line_buffer()
        options = []
        
        # Determine if we are completing a command or an argument
        if " " not in line.lstrip():
            # 1. Start with matching builtins
            options = [b for b in builtins_list if b.startswith(text)]

            # 2. Search for executables in PATH
            path_env = os.environ.get("PATH", "")
            paths = path_env.split(os.pathsep)
            
            for path in paths:
                if os.path.isdir(path):
                    try:
                        for filename in os.listdir(path):
                            if filename.startswith(text):
                                full_path = os.path.join(path, filename)
                                if os.path.isfile(full_path) and os.access(full_path, os.X_OK):
                                    options.append(filename)
                    except PermissionError:
                        continue
        else:
            # --- FILENAME COMPLETION (Current Directory & Nested Paths) ---
            if "/" in text:
                # 1. Find the last slash to separate the directory from the search prefix
                last_slash_idx = text.rfind("/")
                dir_path = text[: last_slash_idx + 1]  # e.g., 'path/to/'
                prefix = text[last_slash_idx + 1 :]  # e.g., 'f'
                search_dir = dir_path
            else:
                dir_path = ""
                prefix = text
                search_dir = "."

            try:
                # 2. Make sure the directory actually exists before searching
                if os.path.isdir(search_dir):
                    for filename in os.listdir(search_dir):
                        # Filter out '.' and '..' to avoid matching parent dirs
                        if filename in [".", ".."]:
                            continue
                        if filename.startswith(prefix):
                            # 3. Prepend the directory path back onto the result!
                            options.append(dir_path + filename)
            except Exception:
                pass

        # Clean up: remove duplicates and sort
        options = sorted(list(set(options)))
        
        # Add the required trailing space to each option
        formatted_options = [opt + " " for opt in options]

        if state < len(formatted_options):
            return formatted_options[state]
        else:
            return None

    # Configure readline to use our completer function
    readline.set_completer(completer)
    # On macOS, the library might be 'libedit', so we handle the binding accordingly
    if 'libedit' in readline.__doc__:
        readline.parse_and_bind("bind ^I rl_complete")
    else:
        readline.parse_and_bind("tab: complete")
    # ----------------------------
    
    while True:
        # readline handles the prompt and input automatically
        try:
            command = input("$ ")
        except EOFError:
            break
        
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
        redirect_type = None # Track if it's stdout (1) or stderr (2)
        mode = "w" # Default to overwrite

        if ">" in args or "1>" in args:
            # Find which operator was used
            op = ">" if ">" in args else "1>"
            idx = args.index(op)
            redirect_file = args[idx + 1]
            redirect_type = 1
            mode = "w"
            args = args[:idx] + args[idx + 2:]
        elif ">>" in args or "1>>" in args:
            # Handle append redirection
            op = ">>" if ">>" in args else "1>>"
            idx = args.index(op)
            redirect_file = args[idx + 1]
            redirect_type = 1
            mode = "a"
            args = args[:idx] + args[idx + 2:]
        elif "2>" in args:
            idx = args.index("2>")
            redirect_file = args[idx + 1]
            redirect_type = 2
            mode = "w"
            args = args[:idx] + args[idx + 2:]
        elif "2>>" in args:
            # Handle standard error append redirection
            idx = args.index("2>>")
            redirect_file = args[idx + 1]
            redirect_type = 2
            mode = "a"
            args = args[:idx] + args[idx + 2:]

        # Setup targets
        out_target = sys.stdout
        err_target = sys.stderr
        f = None
        
        if redirect_file:
            if os.path.dirname(redirect_file):
                os.makedirs(os.path.dirname(redirect_file), exist_ok=True)
            # Use the determined mode ('w' or 'a')
            f = open(redirect_file, mode)
            if redirect_type == 1:
                out_target = f
            else:
                err_target = f

        if base_command == "exit":
            if f: f.close() 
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
                    # Errors go to err_target
                    print(f"cd: {path}: No such file or directory", file=err_target)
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
                    print(f"{type_command}: not found", file=err_target)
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
                # Redirect stdout and stderr accordingly
                subprocess.run([base_command] + args, executable=found_executable, stdout=out_target, stderr=err_target)
            else:
                print(f"{base_command}: command not found", file=err_target)

        # Always close the file if we opened one for this command
        if f:
            f.close()

if __name__ == "__main__":
    main()