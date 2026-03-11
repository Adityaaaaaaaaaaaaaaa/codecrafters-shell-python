import sys
import os
import subprocess
import shlex
import readline

def main():
    
    # --- Autocompletion Setup ---
    builtins_list = ["echo", "exit", "type", "pwd", "cd"]

    def execute_builtin(cmd, args, out_target, err_target, builtins_list):
        """Helper to run builtins with specific targets for redirection/pipes"""
        if cmd == "exit":
            sys.exit(0)
        elif cmd == "echo":
            # REVISION: Removed manual .replace("\\n", "\n")
            # shlex.split() already handles backslashes correctly based on quoting rules.
            output = " ".join(args)
            print(output, file=out_target)
        elif cmd == "pwd":
            print(os.getcwd(), file=out_target)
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
        except EOFError:
            break

        if not command.strip():
            continue

        # --- Pipeline Handling ---
        if "|" in command:
            parts = command.split("|", 1)
            left_parts = shlex.split(parts[0].strip())
            right_parts = shlex.split(parts[1].strip())

            left_cmd = left_parts[0]
            left_args = left_parts[1:]
            right_cmd = right_parts[0]
            right_args = right_parts[1:]

            try:
                # Use a Pipe to connect them
                r, w = os.pipe()
                
                # EXECUTE LEFT SIDE
                if left_cmd in builtins_list:
                    # Run builtin and write to the pipe
                    with os.fdopen(w, 'w') as pipe_write:
                        execute_builtin(left_cmd, left_args, pipe_write, sys.stderr, builtins_list)
                    # For builtins, we don't need a process handle
                    p1_stdout = os.fdopen(r, 'r')
                else:
                    # Run external process
                    p1 = subprocess.Popen(left_parts, stdout=w)
                    os.close(w)
                    p1_stdout = os.fdopen(r, 'r')

                # EXECUTE RIGHT SIDE
                if right_cmd in builtins_list:
                    # Builtin as a sink (like 'type')
                    # We usually don't need the stdin for 'type', but we must consume p1's output
                    execute_builtin(right_cmd, right_args, sys.stdout, sys.stderr, builtins_list)
                    p1_stdout.close()
                else:
                    # External process as sink
                    p2 = subprocess.Popen(right_parts, stdin=p1_stdout)
                    p1_stdout.close()
                    p2.wait()
                    
            except Exception as e:
                print(f"shell: {e}")
            continue
        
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
        
        # Redirection logic
        # [Omitting for brevity, but remains in your actual code...]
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