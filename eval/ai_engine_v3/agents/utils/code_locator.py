import os

class CodeLocator:
    @staticmethod
    def _normalize(text: str) -> str:
        """
        Removes all whitespace to make matching robust against indentation errors.
        """
        return "".join(text.split())

    @staticmethod
    def _find_match_indices(file_lines: list, snippet: str) -> tuple:
        """
        Internal helper to find start and end indices (0-based) of a snippet.
        Returns (start_index, end_index) or (None, None).
        """
        if not snippet:
            return None, None

        # Clean up snippet lines
        snippet_lines = [line for line in snippet.strip().split('\n') if line.strip()]
        if not snippet_lines:
            return None, None

        # We match based on the FIRST line of the snippet
        target_first = CodeLocator._normalize(snippet_lines[0])
        
        for i, line in enumerate(file_lines):
            # Normalize the file line for comparison
            current_file_line = CodeLocator._normalize(line)
            
            # If the first line matches, check the subsequent lines
            if target_first in current_file_line:
                match = True
                # Check if the rest of the block matches
                for j in range(1, len(snippet_lines)):
                    if (i + j) >= len(file_lines):
                        match = False
                        break
                    
                    file_next = CodeLocator._normalize(file_lines[i + j])
                    snippet_next = CodeLocator._normalize(snippet_lines[j])
                    
                    if snippet_next not in file_next:
                        match = False
                        break
                
                if match:
                    return i, i + len(snippet_lines) - 1  # Return 0-based inclusive start, end

        return None, None
    
    
    
    @staticmethod
    def extract_by_line_numbers(
        file_path: str,
        start_line: int,
        end_line: int,
        context_lines: int = 2,
        max_full_lines: int = 30,
        max_middle_lines: int = 25,
        max_truncate_lines: int = 50
    ) -> dict:
        """
        Extracts code using explicit line numbers (1-based).
        Returns code, line_numbers, line_start, line_end.
        """
        fallback = {
            "line_numbers": f"L{start_line}-{end_line}",
            "code": "Code not found",
            "line_start": start_line,
            "line_end": end_line
        }
        if not os.path.exists(file_path): return fallback

        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                file_lines = f.readlines()

            requested_range = end_line - start_line + 1

            # If the requested range is huge, ignore code and line numbers
            if requested_range > max_truncate_lines:
                return {
                    "line_numbers": "L0-0",
                    "code": "",
                    "line_start": 0,
                    "line_end": 0
                }
            # If moderately large, return middle part
            elif requested_range > max_full_lines:
                start_idx = max(0, start_line - 1)
                end_idx = min(len(file_lines), end_line)
                block = file_lines[start_idx:end_idx]
                block_len = len(block)
                if block_len > max_middle_lines:
                    mid_start = block_len // 2 - max_middle_lines // 2
                    mid_end = mid_start + max_middle_lines
                    middle = "".join(block[mid_start:mid_end])
                    truncated_notice = f"    # ... [Middle {max_middle_lines} lines shown, {block_len - max_middle_lines} lines hidden] ...\n"
                    # Update line numbers and start/end
                    actual_start = start_line + mid_start
                    actual_end = start_line + mid_end - 1
                    return {
                        "line_numbers": f"L{actual_start}-{actual_end}",
                        "code": f"{truncated_notice}{middle}".rstrip(),
                        "line_start": actual_start,
                        "line_end": actual_end
                    }
                else:
                    return {
                        "line_numbers": f"L{start_line}-{end_line}",
                        "code": "".join(block).rstrip(),
                        "line_start": start_line,
                        "line_end": end_line
                    }
            # Otherwise, return full block
            else:
                start_idx = max(0, start_line - 1 - context_lines)
                end_idx = min(len(file_lines), end_line + context_lines)
                extracted_lines = file_lines[start_idx:end_idx]
                actual_start = start_idx + 1
                actual_end = end_idx
                return {
                    "line_numbers": f"L{actual_start}-{actual_end}",
                    "code": "".join(extracted_lines).rstrip(),
                    "line_start": actual_start,
                    "line_end": actual_end
                }
        except Exception as e:
            return {"line_numbers": "Error", "code": str(e), "line_start": start_line, "line_end": end_line}
        
    @staticmethod
    def extract_rich_snippet(file_path: str, snippet: str, context_lines: int = 3, max_display_lines: int = 15) -> dict:
        """
        Locates the snippet, adds context, and truncates if too long.
        
        Args:
            file_path: Path to real file.
            snippet: The code provided by LLM.
            context_lines: How many extra lines to show above/below (for small matches).
            max_display_lines: Max lines to return before truncating the middle.
            
        Returns:
            dict: { "line_numbers": "L10-15", "code": "def foo()..." }
        """
        fallback = {"line_numbers": "Unknown", "code": snippet}

        if not os.path.exists(file_path):
            return fallback

        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                file_lines = f.readlines()

            # 1. Find the exact location
            start_idx, end_idx = CodeLocator._find_match_indices(file_lines, snippet)
            
            if start_idx is None:
                return fallback

            # 2. Expand Context (Upper and Lower)
            # We go up 'context_lines' but not below 0
            expanded_start = max(0, start_idx - context_lines)
            # We go down 'context_lines' but not past EOF
            expanded_end = min(len(file_lines) - 1, end_idx + context_lines)

            # 3. Extract the raw block with context
            extracted_lines = file_lines[expanded_start : expanded_end + 1]
            
            # Calculate human-readable line numbers based on the EXPANDED block
            # (Or do you want the specific match lines? Usually specific match is better for the label)
            line_label = f"L{start_idx + 1}-{end_idx + 1}"

            # 4. Smart Truncation (If block is too huge)
            final_code = ""
            if len(extracted_lines) > max_display_lines:
                # Keep top 5 and bottom 5 (adjust logic as needed)
                head = "".join(extracted_lines[:5])
                tail = "".join(extracted_lines[-5:])
                final_code = f"{head}    # ... [Code Truncated: {len(extracted_lines) - 10} lines hidden] ...\n{tail}"
            else:
                final_code = "".join(extracted_lines)

            return {
                "line_numbers": line_label,
                "code": final_code.rstrip() # Remove trailing newlines
            }

        except Exception as e:
            print(f"[CodeLocator] Error: {e}")
            return fallback

    # Keep this wrapper for backward compatibility if needed
    @staticmethod
    def find_lines(file_path: str, snippet: str) -> str:
        res = CodeLocator.extract_rich_snippet(file_path, snippet)
        return res["line_numbers"]