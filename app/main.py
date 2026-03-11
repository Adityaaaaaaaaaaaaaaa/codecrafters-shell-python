import sys
import os
import subprocess
import shlex
import readline

# Keep track of where the session history started
session_start_index = 0

def save_history():
    """Helper to save the current memory history to the HISTFILE if it exists"""
    hist_file_env = os.environ.get("HISTFILE")
    if hist_file_env:
        try:
            # Ensure the directory exists
            dir_name = os.path.dirname(hist_file_env)
            if dir_name:
                os.makedirs(dir_name, exist_ok=True)
            # Write the current memory history to the file
            readline.write_history_file(hist_file_env)
        except Exception:
            pass

def main():
    global session_start_index
    
    # --- Load History from HISTFILE on startup ---
    hist_file_env = os.environ.get("HISTFILE")
    if hist_file_env and os.path.exists(hist_file_env):
        try:
            readline.read_history_file(hist_file_env)
        except Exception:
            pass
    
    # Set the starting point for this session after loading existing history
    session_start_index = readline.get_current_history_length()
    
    # --- Autocompletion Setup ---
    # Added "history" to the builtins list
    builtins_list = ["echo", "exit", "type", "pwd", "cd", "history"]

    def execute_builtin(cmd, args, out_target, err_target, builtins_list):
        """Helper to run builtins with specific targets for redirection/pipes"""
        global session_start_index
        if cmd == "exit":
            # Save history before exiting
            save_history()
            sys.exit(0)
        elif cmd == "echo":
            # REVISION: Removed manual .replace("\\n", "\n")
            # shlex.split() already handles backslashes correctly based on quoting rules.
            output = " ".join(args)
            print(output, file=out_target)
            out_target.flush() # Ensure data is sent through the pipe
        elif cmd == "pwd":
            print(os.getcwd(), file=out_target)
            out_target.flush()
        elif cmd == "cd":
            path = args[0] if args else os.path.expanduser("~")
            if path == "~": path = os.path.expanduser("~")
            if os.path.isdir(path):
                os.chdir(path)
            else:
                print(f"cd: {path}: No such file or directory", file=err_target)
        elif cmd == "type":
            if not args: return
            cmd_to_check = args[0]
            if cmd_to_check in builtins_list:
                print(f"{cmd_to_check} is a shell builtin", file=out_target)
            else:
                found = False
                for p in os.environ.get("PATH", "").split(os.pathsep):
                    full = os.path.join(p, cmd_to_check)
                    if os.path.isfile(full) and os.access(full, os.X_OK):
                        print(f"{cmd_to_check} is {full}", file=out_target)
                        found = True
                        break
                if not found:
                    print(f"{cmd_to_check}: not found", file=err_target)
            out_target.flush()
        elif cmd == "history":
            # --- Handle history -r <path> ---
            if args and args[0] == "-r":
                if len(args) > 1:
                    hist_file = args[1]
                    try:
                        with open(hist_file, 'r') as f:
                            for line in f:
                                cmd_line = line.strip()
                                if cmd_line:
                                    readline.add_history(cmd_line)
                        # Reset session start so we don't 'append' loaded commands later
                        session_start_index = readline.get_current_history_length()
                    except FileNotFoundError:
                        print(f"history: {hist_file}: No such file or directory", file=err_target)
                return 

            # --- Handle history -w <path> ---
            elif args and args[0] == "-w":
                if len(args) > 1:
                    hist_file = args[1]
                    try:
                        # Ensure the directory exists
                        dir_name = os.path.dirname(hist_file)
                        if dir_name:
                            os.makedirs(dir_name, exist_ok=True)
                        
                        # Write the current memory history to the file
                        readline.write_history_file(hist_file)
                    except Exception as e:
                        print(f"history: {hist_file}: {e}", file=err_target)
                return
            
            # --- Handle history -a <path> ---
            elif args and args[0] == "-a":
                if len(args) > 1:
                    hist_file = args[1]
                    current_len = readline.get_current_history_length()
                    try:
                        with open(hist_file, 'a') as f:
                            # Append only commands added since shell start or last -a
                            for i in range(session_start_index + 1, current_len + 1):
                                item = readline.get_history_item(i)
                                if item:
                                    f.write(item + "\n")
                        # Update index so next -a only grabs brand new commands
                        session_start_index = current_len
                    except Exception as e:
                        print(f"history: {hist_file}: {e}", file=err_target)
                return

            # Fetch and display the command history from the readline buffer
            total_history = readline.get_current_history_length()
            
            # Check if a limit <n> was provided
            start_index = 1
            if args:
                try:
                    n = int(args[0])
                    # Calculate starting point to show only last 'n' entries
                    start_index = max(1, total_history - n + 1)
                except ValueError:
                    # If it's not a number, we can default to showing all or handle error
                    pass

            for i in range(start_index, total_history + 1):
                history_item = readline.get_history_item(i)
                # Format with right-aligned index
                print(f"{i:>5}  {history_item}", file=out_target)
            out_target.flush()

    def completer(text, state):
        line = readline.get_line_buffer()
        options = []
        
        # Determine if we are completing a command or an argument
        if " " not in line.lstrip():
            # 1. Command matches
            # Add matching builtins
            for b in builtins_list:
                if b.startswith(text):
                    options.append(b)

            # 2. Search for executables in PATH
            path_env = os.environ.get("PATH", "")
            paths = path_env.split(os.pathsep)
            
            for path in paths:
                if os.path.isdir(path):
                    try:
                        for filename in os.listdir(path):
                            if filename.startswith(text):
                                full_p = os.path.join(path, filename)
                                if os.path.isfile(full_p) and os.access(full_p, os.X_OK):
                                    options.append(filename)
                    except PermissionError:
                        continue
            
            # UNIQUE FIX: Sort and unique first
            options = sorted(list(set(options)))
            
            # If there is only ONE match, add a trailing space
            if len(options) == 1:
                options = [options[0] + " "]
                
        else:
            # 2. Filename completion (Nested & Current)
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
                        # CRITICAL: Ignore . and .. to prevent "apple/mango/apple" loops
                        if filename in [".", ".."]:
                            continue
                            
                        if filename.startswith(prefix):
                            full_path = dir_path + filename
                            
                            # Handle directory vs file completion
                            if os.path.isdir(full_path):
                                options.append(full_path + "/")
                            else:
                                options.append(full_path + " ")
            except Exception:
                pass

            # Sort and unique for filenames
            options = sorted(list(set(options)))

        if state < len(options):
            return options[state]
        else:
            return None

    # Setup Readline
    readline.set_completer(completer)
    # Ensure characters like / don't break the 'text' argument in completer
    readline.set_completer_delims(' \t\n;') 
    
    if 'libedit' in readline.__doc__:
        readline.parse_and_bind("bind ^I rl_complete")
    else:
        readline.parse_and_bind("tab: complete")
    
    while True:
        # readline handles the prompt and input automatically
        try:
            command = input("$ ")
            # REVISION: Removed manual add_history because input() already adds it.
        except EOFError:
            # Save history on Ctrl+D
            save_history()
            break

        if not command.strip():
            continue

        # --- Pipeline Handling ---
        if "|" in command:
            cmd_segments = [s.strip() for s in command.split("|")]
            prev_stdin = None
            processes = []

            try:
                for i, segment in enumerate(cmd_segments):
                    parts = shlex.split(segment)
                    if not parts: continue
                    
                    cmd_name = parts[0]
                    cmd_args = parts[1:]
                    
                    # Create pipe if not the last command
                    if i < len(cmd_segments) - 1:
                        r, w = os.pipe()
                    else:
                        r, w = None, None

                    # Execution logic
                    if cmd_name in builtins_list:
                        # Builtin Output Target
                        if w is not None:
                            target = os.fdopen(w, 'w')
                        else:
                            target = sys.stdout
                        
                        execute_builtin(cmd_name, cmd_args, target, sys.stderr, builtins_list)
                        
                        # Close target if it's a pipe to signal EOF to the next command
                        if w is not None:
                            target.close()
                    else:
                        # External Output Target
                        stdout_target = w if w is not None else sys.stdout
                        stdin_source = prev_stdin if prev_stdin else None
                        
                        proc = subprocess.Popen(parts, stdin=stdin_source, stdout=stdout_target)
                        processes.append(proc)
                        
                        # Close the write-end in parent; child has its own copy
                        if w is not None:
                            os.close(w)
                    
                    # Clean up the previous command's read-end
                    if prev_stdin:
                        prev_stdin.close()
                    
                    # Set up stdin for the next command in the chain
                    if r is not None:
                        prev_stdin = os.fdopen(r, 'r')
                    else:
                        prev_stdin = None

                # Wait for all external processes to finish
                for p in processes:
                    p.wait()

            except Exception as e:
                print(f"shell: {e}")
            continue
        
        # 2. Use shlex.split instead of command.split()
        try:
            command_parts = shlex.split(command)
        except ValueError as e:
            print(f"shell: {e}")
            continue

        if not command_parts:
            continue
            
        base_command = command_parts[0]
        args = command_parts[1:]
        
        # Redirection logic omitted for brevity...
        redirect_file = None
        redirect_type = None
        mode = "w"

        if ">" in args or "1>" in args:
            # Find which operator was used
            op = ">" if ">" in args else "1>"
            idx = args.index(op)
            redirect_file = args[idx + 1]
            redirect_type = 1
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

        # Command handling
        if base_command in builtins_list:
            execute_builtin(base_command, args, out_target, err_target, builtins_list)
        else:
            # External Programs
            found_exe = None
            for p in os.environ.get("PATH", "").split(os.pathsep):
                full = os.path.join(p, base_command)
                if os.path.isfile(full) and os.access(full, os.X_OK):
                    found_exe = full
                    break
            
            if found_exe:
                subprocess.run([base_command] + args, executable=found_exe, stdout=out_target, stderr=err_target)
            else:
                print(f"{base_command}: command not found", file=err_target)

        # Always close the file if we opened one for this command
        if f:
            f.close()

if __name__ == "__main__":
    main()