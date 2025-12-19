

import os
import ast
import git
import re
from typing import List, Dict, Any

class IndexerAgent:
    """
    Module 1: The Indexer
    Responsibility: Clone the repo to a persistent sandbox and map the codebase.
    """
    
    # Directories to ignore during analysis
    EXCLUDE_DIRS = {
        'venv', '.venv', 'env', '.env', 
        '__pycache__', '.git', 'node_modules', 
        'build', 'dist', '.idea', '.vscode',
        'coverage', '.next', '.nuxt', 'target', 'bin', 'obj'
    }

    EXCLUDE_FILES = {
    'requirements.txt', 'Pipfile', 'Pipfile.lock', 'poetry.lock',
    'package-lock.json', 'yarn.lock', 'Dockerfile', 'docker-compose.yaml',
    '.env', '.env.example', '.gitignore', 'LICENSE', 'setup.py'
}
    
    # Extensions to analyze for code structure
    CODE_EXTENSIONS = {
        '.py': 'python',
        '.js': 'javascript',
        '.jsx': 'javascript',
        '.ts': 'typescript',
        '.tsx': 'typescript',
        '.go': 'go',
        '.java': 'java',
        '.rb': 'ruby',
        '.php': 'php'
    }

    # Binary or non-text extensions to skip
    SKIP_EXTENSIONS = {
        '.png', '.jpg', '.jpeg', '.gif', '.ico', '.svg', 
        '.woff', '.woff2', '.ttf', '.eot', 
        '.pyc', '.pyo', '.pyd', '.so', '.dll', '.exe', '.bin',
        '.zip', '.tar', '.gz', '.pdf', '.DS_Store', '.map'
    }

    def __init__(self, sandbox_dir: str = "./sandbox"):
        """
        Initialize the Indexer with a target sandbox directory.
        """
        self.sandbox_dir = sandbox_dir
        
        # Create the sandbox folder if it doesn't exist
        if not os.path.exists(self.sandbox_dir):
            os.makedirs(self.sandbox_dir)

    def clone_repo(self, repo_url: str) -> str:
        """
        Clones a git repository into the sandbox.
        Returns the local path to the cloned repo.
        """
        repo_name = repo_url.split('/')[-1].replace('.git', '')
        local_path = os.path.join(self.sandbox_dir, repo_name)
        
        try:
            if os.path.exists(local_path):
                print(f"[Indexer] Repo already exists at {local_path}. Using existing...")
                return local_path
            
            print(f"[Indexer] Cloning {repo_url} into {local_path}...")
            git.Repo.clone_from(repo_url, local_path)
            print("[Indexer] Clone successful.")
            return local_path
            
        except git.exc.GitCommandError as e:
            print(f"[Indexer] Error cloning repo: {e}")
            raise e
        except Exception as e:
            print(f"[Indexer] Unexpected error: {e}")
            raise e

    def _extract_python_metadata(self, content: str) -> Dict[str, Any]:
        """Extracts comprehensive metadata from Python files using AST."""
        metadata = {
            "imports": [],
            "classes": [],
            "functions": [],
            "decorators": [],
            "global_variables": [],
            "async_functions": []
        }
        try:
            tree = ast.parse(content)
            imports = set()
            decorators = set()
            
            for node in ast.walk(tree):
                # Imports
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        imports.add(alias.name)
                elif isinstance(node, ast.ImportFrom):
                    if node.module:
                        imports.add(node.module)
                
                # Classes with inheritance info
                elif isinstance(node, ast.ClassDef):
                    class_info = node.name
                    if node.bases:
                        bases = [self._get_name(base) for base in node.bases]
                        class_info = f"{node.name}({', '.join(filter(None, bases))})"
                    metadata["classes"].append(class_info)
                    
                    # Extract decorators from classes
                    for dec in node.decorator_list:
                        decorators.add(self._get_name(dec))
                
                # Functions (regular and async)
                elif isinstance(node, ast.FunctionDef):
                    metadata["functions"].append(node.name)
                    # Extract decorators
                    for dec in node.decorator_list:
                        decorators.add(self._get_name(dec))
                
                elif isinstance(node, ast.AsyncFunctionDef):
                    metadata["async_functions"].append(node.name)
                    for dec in node.decorator_list:
                        decorators.add(self._get_name(dec))
                
                # Global variables (assignments at module level)
                elif isinstance(node, ast.Assign) and isinstance(node.col_offset, int) and node.col_offset == 0:
                    for target in node.targets:
                        if isinstance(target, ast.Name):
                            # Exclude private variables and constants in all caps
                            if not target.id.startswith('_') and not target.id.isupper():
                                metadata["global_variables"].append(target.id)
            
            metadata["imports"] = sorted(list(imports))
            metadata["decorators"] = sorted(list(filter(None, decorators)))
            
        except Exception:
            pass
        
        # Remove empty fields
        return {k: v for k, v in metadata.items() if v}
    
    def _get_name(self, node):
        """Helper to extract name from AST node."""
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            return f"{self._get_name(node.value)}.{node.attr}"
        elif isinstance(node, ast.Call):
            return self._get_name(node.func)
        return None

    def _extract_regex_metadata(self, content: str, lang: str) -> Dict[str, Any]:
        """Extracts comprehensive metadata from various languages using advanced Regex."""
        metadata = {
            "imports": [],
            "classes": [],
            "functions": [],
            "components": [],
            "hooks": [],
            "exports": [],
            "state_management": [],
            "api_calls": []
        }
        
        if lang in ['javascript', 'typescript']:
            # === IMPORTS ===
            # import X from 'module'
            import_default = re.findall(r'import\s+(\w+)\s+from\s+[\'"]([^\'"]+)[\'"]', content)
            # import { X, Y } from 'module'
            import_named = re.findall(r'import\s+\{([^}]+)\}\s+from\s+[\'"]([^\'"]+)[\'"]', content)
            # import * as X from 'module'
            import_star = re.findall(r'import\s+\*\s+as\s+(\w+)\s+from\s+[\'"]([^\'"]+)[\'"]', content)
            # require('module')
            require_matches = re.findall(r'require\s*\(\s*[\'"]([^\'"]+)[\'"]\s*\)', content)
            
            all_imports = set()
            for _, module in import_default:
                all_imports.add(module)
            for _, module in import_named:
                all_imports.add(module)
            for _, module in import_star:
                all_imports.add(module)
            all_imports.update(require_matches)
            metadata["imports"] = sorted(list(all_imports))
            
            # === CLASSES ===
            # class ClassName extends X
            classes = re.findall(r'class\s+(\w+)(?:\s+extends\s+(\w+))?', content)
            metadata["classes"] = [cls[0] for cls in classes]
            
            # === FUNCTIONS ===
            functions_set = set()
            # function name()
            functions_set.update(re.findall(r'function\s+(\w+)\s*\(', content))
            # const/let/var name = function()
            functions_set.update(re.findall(r'(?:const|let|var)\s+(\w+)\s*=\s*function\s*\(', content))
            # const/let/var name = () =>
            functions_set.update(re.findall(r'(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s+)?\([^)]*\)\s*=>', content))
            # async function name()
            functions_set.update(re.findall(r'async\s+function\s+(\w+)\s*\(', content))
            # name: function() or name: () =>
            functions_set.update(re.findall(r'(\w+)\s*:\s*(?:async\s+)?(?:function\s*\(|\([^)]*\)\s*=>)', content))
            # export function name()
            functions_set.update(re.findall(r'export\s+(?:async\s+)?function\s+(\w+)\s*\(', content))
            
            metadata["functions"] = sorted(list(functions_set))
            
            # === REACT COMPONENTS ===
            components_set = set()
            # Function components: function Component() or const Component = () =>
            # Look for JSX return or components starting with capital letter
            func_components = re.findall(r'(?:function|const)\s+([A-Z]\w+)\s*(?:=\s*)?(?:\([^)]*\))?\s*(?:=>)?\s*\{', content)
            components_set.update(func_components)
            # export default Component
            default_exports = re.findall(r'export\s+default\s+(\w+)', content)
            components_set.update([c for c in default_exports if c[0].isupper()])
            
            metadata["components"] = sorted(list(components_set))
            
            # === REACT HOOKS ===
            hooks_set = set()
            # useState, useEffect, useContext, custom hooks
            hooks_set.update(re.findall(r'(use[A-Z]\w+)\s*\(', content))
            metadata["hooks"] = sorted(list(hooks_set))
            
            # === EXPORTS ===
            exports_set = set()
            # export const/let/var name
            exports_set.update(re.findall(r'export\s+(?:const|let|var)\s+(\w+)', content))
            # export { name1, name2 }
            named_exports = re.findall(r'export\s+\{([^}]+)\}', content)
            for export_list in named_exports:
                exports_set.update([e.strip().split()[0] for e in export_list.split(',')])
            # export default
            exports_set.update(re.findall(r'export\s+default\s+(\w+)', content))
            
            metadata["exports"] = sorted(list(exports_set))
            
            # === STATE MANAGEMENT ===
            state_set = set()
            # Redux: useDispatch, useSelector, createSlice
            if 'redux' in content.lower() or 'useDispatch' in content or 'useSelector' in content:
                state_set.add('Redux')
            # Context API
            if 'createContext' in content or 'useContext' in content:
                state_set.add('Context API')
            # Zustand
            if 'zustand' in content.lower() or 'create(' in content:
                state_set.add('Zustand')
            # Recoil
            if 'recoil' in content.lower():
                state_set.add('Recoil')
            # MobX
            if 'mobx' in content.lower() or 'observable' in content:
                state_set.add('MobX')
            
            metadata["state_management"] = sorted(list(state_set))
            
            # === API CALLS ===
            api_set = set()
            # fetch()
            if re.search(r'fetch\s*\(', content):
                api_set.add('fetch')
            # axios
            if re.search(r'axios\s*\.', content):
                api_set.add('axios')
            # XMLHttpRequest
            if 'XMLHttpRequest' in content:
                api_set.add('XMLHttpRequest')
            # React Query
            if re.search(r'use(?:Query|Mutation)', content):
                api_set.add('React Query')
            # SWR
            if 'useSWR' in content:
                api_set.add('SWR')
            
            metadata["api_calls"] = sorted(list(api_set))

        elif lang == 'java':
            metadata["imports"] = re.findall(r'import\s+([\w\.]+);', content)
            metadata["classes"] = re.findall(r'(?:public\s+)?class\s+(\w+)', content)
            metadata["functions"] = re.findall(r'(?:public|private|protected|static|\s)+[\w\<\>\[\]]+\s+(\w+)\s*\([^\)]*\)\s*\{', content)

        elif lang == 'go':
            metadata["imports"] = re.findall(r'import\s+"(.*?)"', content)
            metadata["functions"] = re.findall(r'func\s+(?:\(\w+\s+\*?\w+\)\s+)?(\w+)', content)
            metadata["classes"] = re.findall(r'type\s+(\w+)\s+struct', content)

        elif lang == 'ruby':
            metadata["classes"] = re.findall(r'class\s+(\w+)', content)
            metadata["functions"] = re.findall(r'def\s+(\w+)', content)
            
        elif lang == 'php':
            metadata["imports"] = re.findall(r'use\s+([\w\\]+);', content)
            metadata["classes"] = re.findall(r'class\s+(\w+)', content)
            metadata["functions"] = re.findall(r'function\s+(\w+)\s*\(', content)

        return metadata

    def analyze_file(self, file_path: str) -> Dict[str, Any]:
        """
        Generic file analysis.
        - Calculates line counts for ALL text files.
        - Extracts comprehensive metadata based on file extension.
        """
        _, ext = os.path.splitext(file_path)
        if ext.lower() in self.SKIP_EXTENSIONS:
            return None

        file_metadata = {
            "file_path": file_path,
            "line_count": 0,
            "imports": [],
            "classes": [],
            "functions": [],
            "components": [],
            "hooks": [],
            "exports": [],
            "state_management": [],
            "api_calls": []
        }

        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            
            file_metadata["line_count"] = len(content.splitlines())
            
            lang = self.CODE_EXTENSIONS.get(ext.lower())
            
            if lang == 'python':
                py_meta = self._extract_python_metadata(content)
                file_metadata.update(py_meta)
                # Keep the new fields even if not populated for Python
            elif lang:
                reg_meta = self._extract_regex_metadata(content, lang)
                file_metadata.update(reg_meta)
            
            # Clean up empty fields to reduce noise
            file_metadata = {k: v for k, v in file_metadata.items() if v or k in ['file_path', 'line_count']}
                
        except Exception:
            return None

        return file_metadata

    def scan_all_files(self, repo_path: str) -> List[str]:
        """
        Returns a structured list showing directory hierarchy.
        """
        all_files = []
        MAX_ITEMS_PER_FOLDER = 2
        
        try:
            main_items = sorted(os.listdir(repo_path))
            
            for item in main_items:
                if item in self.EXCLUDE_DIRS or item.startswith('.'):
                    continue

                item_path = os.path.join(repo_path, item)
                
                if os.path.isfile(item_path):
                    all_files.append(item)
                elif os.path.isdir(item_path):
                    all_files.append(f"{item}/")
                    try:
                        subfolder_items = sorted(os.listdir(item_path))
                        # Filter subitems
                        subfolder_items = [x for x in subfolder_items if x not in self.EXCLUDE_DIRS and not x.startswith('.')]
                        
                        for subitem in subfolder_items[:MAX_ITEMS_PER_FOLDER]:
                            subitem_path = os.path.join(item_path, subitem)
                            if os.path.isdir(subitem_path):
                                all_files.append(f"{item}/{subitem}/")
                            else:
                                all_files.append(f"{item}/{subitem}")
                        
                        if len(subfolder_items) > MAX_ITEMS_PER_FOLDER:
                            all_files.append(f"{item}/...")
                            
                    except Exception:
                        pass
        except Exception as e:
            print(f"[Indexer] Warning: Could not read main directory: {e}")
        
        return all_files
    
    def index_repo(self, repo_path: str) -> Dict[str, Any]:
        """
        Main function to walk the repo and build the map.
        """
        repo_map = {
            "repo_name": os.path.basename(repo_path),
            "total_lines": 0,
            "files": [],
            "all_files": []
        }

        print(f"[Indexer] Analyzing repository structure...")

        # Walk through the entire directory tree
        for root, dirs, files in os.walk(repo_path, topdown=True):
            # Modify dirs in-place to skip excluded directories
            dirs[:] = [d for d in dirs if d not in self.EXCLUDE_DIRS and not d.startswith('.')]
            
            for file in files:
                if file in self.EXCLUDE_FILES and file.lower() != 'readme.md':
                    continue 
                if file.startswith('.'): continue
                full_path = os.path.abspath(os.path.join(root, file))
                
                # Analyze the file
                data = self.analyze_file(full_path)
                
                if data:
                    # Store relative path
                    data["file_path"] = os.path.relpath(full_path, repo_path)
                    repo_map["files"].append(data)
                    repo_map["total_lines"] += data["line_count"]

        # Generate the visual structure list
        repo_map["all_files"] = self.scan_all_files(repo_path)

        print(f"[Indexer] Analysis complete.")
        print(f"  - Scanned {len(repo_map['files'])} files with metadata")
        print(f"  - Found {len(repo_map['all_files'])} items in structure view")
        
        return repo_map

# --- Testing block ---
if __name__ == "__main__":
    import json
    # Test URL
    REPO_URL = "https://github.com/KeeerthanaMG/Gmail_processing_backend.git"
    agent = IndexerAgent()
    try:
        local_path = agent.clone_repo(REPO_URL)# filepath: /Users/happyfox/Documents/evaluation/eval/ai_engine_v3/indexer.py
        
        
        # 2. Index
        metadata = agent.index_repo(local_path)
        
        # 3. Print Result
        print(json.dumps(metadata, indent=2))
        
        # Save to file (optional, just for checking)
        with open("repo_metadata.json", "w") as f:
            json.dump(metadata, f, indent=2)
            
    except Exception as e:
        print(f"Failed: {e}")
