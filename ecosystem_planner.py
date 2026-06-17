#!/usr/bin/env python3
"""
Ecosystem Planner - Terminal-based hierarchical taxonomy management system
SQL-like interface for biological classification with custom clade support
"""

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

class EcosystemPlanner:
    def __init__(self, data_dir: str = "./ecosystem_data"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)
        self.main_file = self.data_dir / "ecosystem.json"
        self.builtin_claves = ["domain", "kingdom", "phylum", "class", "genus"]
        self.data = self.load_data()

    def load_data(self) -> Dict:
        """Load ecosystem data from JSON file"""
        if self.main_file.exists():
            with open(self.main_file, 'r') as f:
                return json.load(f)
        return {"domains": []}

    def save_data(self):
        """Save ecosystem data to JSON file"""
        with open(self.main_file, 'w') as f:
            json.dump(self.data, f, indent=2)

    def save_description(self, clave_path: str, key: str, value: str):
        """Save description to separate .record.json file"""
        safe_name = clave_path.replace("/", "_").replace(" ", "_")
        record_file = self.data_dir / f"{safe_name}.record.json"
        
        records = {}
        if record_file.exists():
            with open(record_file, 'r') as f:
                records = json.load(f)
        
        if "descriptions" not in records:
            records["descriptions"] = {}
        
        records["descriptions"][key] = value
        
        with open(record_file, 'w') as f:
            json.dump(records, f, indent=2)

    def load_description(self, clave_path: str) -> Dict:
        """Load descriptions from .record.json file"""
        safe_name = clave_path.replace("/", "_").replace(" ", "_")
        record_file = self.data_dir / f"{safe_name}.record.json"
        
        if record_file.exists():
            with open(record_file, 'r') as f:
                records = json.load(f)
                return records.get("descriptions", {})
        return {}

    def parse_hierarchy(self, hierarchy_str: str) -> Dict[str, str]:
        """Parse hierarchy input like 'domain:Eukaryota kingdom:Animalia phylum:Chordata'"""
        hierarchy = {}
        parts = hierarchy_str.split()
        for part in parts:
            if ':' in part:
                clave, value = part.split(':', 1)
                hierarchy[clave.lower()] = value
        return hierarchy

    def find_node(self, hierarchy: Dict[str, str]) -> Optional[Tuple[Dict, List[str]]]:
        """Find a node in the hierarchy tree. Returns (node, path)"""
        current = self.data
        path = []
        
        for clave in self.builtin_claves:
            if clave not in hierarchy:
                break
            
            target_name = hierarchy[clave]
            
            # Navigate to correct key in data structure
            if clave == "domain":
                key = "domains"
            else:
                key = f"{clave}s"
            
            if key not in current or not isinstance(current[key], list):
                current[key] = []
            
            # Find matching entry
            found = False
            for item in current[key]:
                if item.get("name") == target_name:
                    current = item
                    path.append((key, target_name))
                    found = True
                    break
            
            if not found:
                return None
        
        return current, path

    def mutate(self, parent_clave: str, child_clave: str, parent_name: str, child_name: str):
        """Mutate: change parent-child relationship (create or update)"""
        hierarchy = {parent_clave: parent_name}
        result = self.find_node(hierarchy)
        
        if result is None:
            print(f"❌ Parent {parent_clave}:{parent_name} not found")
            return
        
        node, _ = result
        
        child_key = f"{child_clave}s"
        if child_key not in node:
            node[child_key] = []
        
        # Check if child already exists
        existing = next((c for c in node[child_key] if c.get("name") == child_name), None)
        if existing:
            print(f"✓ {child_clave}:{child_name} already exists under {parent_clave}:{parent_name}")
        else:
            new_child = {"name": child_name}
            if child_clave == "genus":
                new_child["species"] = []
            node[child_key].append(new_child)
            print(f"✓ Created {child_clave}:{child_name} under {parent_clave}:{parent_name}")
        
        self.save_data()

    def root(self, parent_clave: str, parent_name: str, child_clave: str, child_name: str):
        """Root: create a new hierarchy branch from scratch"""
        # Build full hierarchy from builtin claves + custom clade
        print(f"\n📋 Building hierarchy for {child_clave}:{child_name}...")
        
        hierarchy = {}
        all_claves = self.builtin_claves + [child_clave]
        
        # Prompt for missing builtin claves
        for clave in self.builtin_claves:
            if clave == parent_clave:
                hierarchy[clave] = parent_name
                break
            else:
                value = input(f"  Enter {clave} name: ").strip()
                if not value:
                    print("❌ Cancelled")
                    return
                hierarchy[clave] = value
        
        # Now navigate/create to the parent
        current = self.data
        created_path = []
        
        for clave in self.builtin_claves:
            if clave not in hierarchy:
                break
            
            value = hierarchy[clave]
            key = "domains" if clave == "domain" else f"{clave}s"
            
            if key not in current:
                current[key] = []
            
            # Find or create
            node = next((n for n in current[key] if n.get("name") == value), None)
            if not node:
                node = {"name": value}
                current[key].append(node)
                created_path.append(f"{clave}:{value}")
            
            current = node
        
        # Add the custom clade
        if parent_clave in hierarchy:
            clade_key = f"{child_clave}s"
            if clade_key not in current:
                current[clade_key] = []
            
            new_node = {"name": child_name}
            if child_clave == "genus":
                new_node["species"] = []
            
            current[clade_key].append(new_node)
            created_path.append(f"{child_clave}:{child_name}")
            
            print(f"✓ Root created: {' > '.join(created_path)}")
            self.save_data()

    def desc(self, species_name: str, description_key: str, description_value: str):
        """Add description to a species"""
        # Find species in tree
        def find_species(node, target_name):
            if isinstance(node, dict):
                if "species" in node and isinstance(node["species"], list):
                    for sp in node["species"]:
                        if isinstance(sp, str) and sp == target_name:
                            return True
                        elif isinstance(sp, dict) and sp.get("name") == target_name:
                            return True
                for key, value in node.items():
                    if find_species(value, target_name):
                        return True
            elif isinstance(node, list):
                for item in node:
                    if find_species(item, target_name):
                        return True
            return False
        
        if find_species(self.data, species_name):
            self.save_description(species_name, description_key, description_value)
            print(f"✓ Description added: {species_name}.{description_key} = {description_value}")
        else:
            print(f"❌ Species {species_name} not found")

    def create_species(self, parent_clave: str, parent_name: str, species_name: str):
        """Create a new species (spaceless name)"""
        if " " in species_name:
            print("❌ Species name must not contain spaces")
            return
        
        hierarchy = {parent_clave: parent_name}
        result = self.find_node(hierarchy)
        
        if result is None:
            print(f"❌ Parent {parent_clave}:{parent_name} not found")
            return
        
        node, _ = result
        
        if "species" not in node:
            node["species"] = []
        
        if species_name not in node["species"]:
            node["species"].append(species_name)
            print(f"✓ Created species:{species_name} under {parent_clave}:{parent_name}")
            self.save_data()
        else:
            print(f"✓ Species:{species_name} already exists")

    def find(self, start_clave: str, name: str, depth: int = 1):
        """Find a node and show sub-nodes at specified depth"""
        hierarchy = {start_clave: name}
        result = self.find_node(hierarchy)
        
        if result is None:
            print(f"❌ {start_clave}:{name} not found")
            return
        
        node, path = result
        
        print(f"\n📍 Found: {start_clave}:{name}")
        self._print_tree(node, depth, 0)

    def _print_tree(self, node: Dict, max_depth: int, current_depth: int, indent: str = ""):
        """Recursively print tree structure"""
        if current_depth >= max_depth:
            return
        
        # Print builtin claves
        for clave in self.builtin_claves:
            key = f"{clave}s"
            if key in node and isinstance(node[key], list):
                for item in node[key]:
                    if isinstance(item, dict):
                        print(f"{indent}├─ {clave}: {item.get('name')}")
                        self._print_tree(item, max_depth, current_depth + 1, indent + "│  ")
        
        # Print custom clades
        for key in node:
            if key.startswith("clade") and isinstance(node[key], list):
                clave = key[:-1]  # Remove 's' from end
                for item in node[key]:
                    if isinstance(item, dict):
                        print(f"{indent}├─ {clave}: {item.get('name')}")
                        self._print_tree(item, max_depth, current_depth + 1, indent + "│  ")
        
        # Print species
        if "species" in node and isinstance(node["species"], list):
            for sp in node["species"]:
                sp_name = sp if isinstance(sp, str) else sp.get("name", sp)
                print(f"{indent}├─ species: {sp_name}")

    def find_clade(self, parent_clave: str, parent_name: str, sub_depth: int = 1):
        """Find and navigate using 'find parentclave name sub depth' syntax"""
        hierarchy = {parent_clave: parent_name}
        result = self.find_node(hierarchy)
        
        if result is None:
            print(f"❌ {parent_clave}:{parent_name} not found")
            return
        
        node, _ = result
        
        print(f"\n📍 Found: {parent_clave}:{parent_name}")
        print(f"   Sub-items (depth {sub_depth}):")
        self._print_tree(node, sub_depth, 0, "   ")

    def query(self, start_clave: str, start_name: str):
        """Interactive query mode to navigate hierarchy"""
        hierarchy = {start_clave: start_name}
        result = self.find_node(hierarchy)
        
        if result is None:
            print(f"❌ Starting point not found: {start_clave}:{start_name}")
            return
        
        node, _ = result
        
        print(f"\n🔍 Query Mode: {start_clave}:{start_name}")
        self._query_interactive(node, hierarchy, 0)

    def _query_interactive(self, node: Dict, hierarchy: Dict, depth: int):
        """Interactive navigation through hierarchy"""
        current_clave_idx = depth if depth < len(self.builtin_claves) else len(self.builtin_claves)
        
        # Show available options
        options = []
        
        # Add builtin claves
        for clave in self.builtin_claves[current_clave_idx:]:
            key = f"{clave}s"
            if key in node and isinstance(node[key], list):
                for item in node[key]:
                    name = item.get("name", "?")
                    options.append((clave, name, item))
        
        # Add custom clades
        for key in node:
            if key.startswith("clade") and isinstance(node[key], list):
                clave = key[:-1]  # Remove 's' from end
                for item in node[key]:
                    if isinstance(item, dict):
                        name = item.get("name", "?")
                        options.append((clave, name, item))
        
        # Add species
        if "species" in node and isinstance(node["species"], list):
            for sp in node["species"]:
                sp_name = sp if isinstance(sp, str) else sp.get("name", sp)
                options.append(("species", sp_name, None))
        
        if not options:
            print("  No sub-items found")
            return
        
        print("\n  Available options:")
        for i, (clave, name, _) in enumerate(options):
            print(f"    {i+1}. {clave}: {name}")
        print(f"    {len(options)+1}. $done$ - Finish")
        
        try:
            choice = input("\n  Select (number or '$done$'): ").strip()
            
            if choice == "$done$" or choice == str(len(options)+1):
                print("  ✓ Query finished")
                return
            
            idx = int(choice) - 1
            if 0 <= idx < len(options):
                clave, name, sub_node = options[idx]
                if clave == "species":
                    descs = self.load_description(name)
                    print(f"\n  📌 Species: {name}")
                    if descs:
                        print("    Descriptions:")
                        for key, value in descs.items():
                            print(f"      {key}: {value}")
                    else:
                        print("    (No descriptions)")
                else:
                    hierarchy[clave] = name
                    self._query_interactive(sub_node, hierarchy, depth + 1)
        except (ValueError, IndexError):
            print("  ❌ Invalid choice")

    def list_all(self, depth: int = 2):
        """List all taxonomies"""
        print("\n🌍 Full Ecosystem:")
        for domain in self.data.get("domains", []):
            print(f"Domain: {domain.get('name')}")
            self._print_tree(domain, depth, 0, "  ")

    def help(self):
        """Show command help"""
        help_text = """
╔════════════════════════════════════════════════════════════════╗
║           🌿 ECOSYSTEM PLANNER - Command Reference 🌿         ║
╚════════════════════════════════════════════════════════════════╝

MUTATIONS & CREATION:
  mutate <parent_clave> <child_clave> <parent_name> <child_name>
    → Create/update parent-child relationship
    → Example: mutate genus Adventura species GameaFantasi

  root <parent_clave> <parent_name> <child_clave> <child_name>
    → Create new hierarchy branch (prompts for missing levels)
    → Example: root kingdom Animalia genus Superaheroa

  species <parent_clave> <parent_name> <species_name>
    → Create new species (spaceless names)
    → Example: species genus Lapia Runaero

DESCRIPTIONS & METADATA:
  desc <species_name> <key> <value>
    → Add description to species
    → Example: desc Supermana color blue

NAVIGATION & QUERIES:
  find <clave> <name> [sub_depth]
    → Find and display taxonomy node with sub-items
    → Example: find kingdom Fictionata
    → Example: find class Fictionali 2

  query <clave> <name>
    → Interactive navigation through hierarchy
    → Example: query domain Eukaryota

UTILITIES:
  list [depth]
    → Show all taxonomies
    → Example: list 3

  help
    → Show this message

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Built-in Claves: domain, kingdom, phylum, class, genus, species
Custom Clades: clade1, clade2, clade3, ... (auto-created as needed)
Species Names: No spaces allowed
Descriptions: Stored in .record.json files per species
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        """
        print(help_text)

def main():
    planner = EcosystemPlanner()
    
    print("""
╔════════════════════════════════════════════════════════════════╗
║         🌿 Welcome to Ecosystem Planner Terminal 🌿           ║
║                    Type 'help' for commands                    ║
╚════════════════════════════════════════════════════════════════╝
    """)
    
    while True:
        try:
            user_input = input("ecosystem> ").strip()
            
            if not user_input:
                continue
            
            if user_input == "help":
                planner.help()
            
            elif user_input == "list":
                planner.list_all()
            
            elif user_input.startswith("list "):
                try:
                    depth = int(user_input.split()[1])
                    planner.list_all(depth)
                except ValueError:
                    print("❌ Usage: list [depth]")
            
            elif user_input.startswith("mutate "):
                parts = user_input[7:].split(maxsplit=3)
                if len(parts) == 4:
                    planner.mutate(parts[0], parts[1], parts[2], parts[3])
                else:
                    print("❌ Usage: mutate <parent_clave> <child_clave> <parent_name> <child_name>")
            
            elif user_input.startswith("root "):
                parts = user_input[5:].split(maxsplit=3)
                if len(parts) == 4:
                    planner.root(parts[0], parts[1], parts[2], parts[3])
                else:
                    print("❌ Usage: root <parent_clave> <parent_name> <child_clave> <child_name>")
            
            elif user_input.startswith("species "):
                parts = user_input[8:].split(maxsplit=2)
                if len(parts) == 3:
                    planner.create_species(parts[0], parts[1], parts[2])
                else:
                    print("❌ Usage: species <parent_clave> <parent_name> <species_name>")
            
            elif user_input.startswith("desc "):
                parts = user_input[5:].split(maxsplit=2)
                if len(parts) == 3:
                    planner.desc(parts[0], parts[1], parts[2])
                else:
                    print("❌ Usage: desc <species_name> <key> <value>")
            
            elif user_input.startswith("find "):
                parts = user_input[5:].split(maxsplit=2)
                if len(parts) >= 2:
                    clave = parts[0]
                    name = parts[1]
                    sub_depth = int(parts[2]) if len(parts) > 2 else 1
                    planner.find_clade(clave, name, sub_depth)
                else:
                    print("❌ Usage: find <clave> <name> [sub_depth]")
            
            elif user_input.startswith("query "):
                parts = user_input[6:].split(maxsplit=1)
                if len(parts) == 2:
                    planner.query(parts[0], parts[1])
                else:
                    print("❌ Usage: query <clave> <name>")
            
            elif user_input in ("exit", "quit"):
                print("👋 Goodbye!")
                break
            
            else:
                print("❌ Unknown command. Type 'help' for available commands.")
        
        except KeyboardInterrupt:
            print("\n👋 Goodbye!")
            break
        except Exception as e:
            print(f"❌ Error: {e}")

if __name__ == "__main__":
    main()
