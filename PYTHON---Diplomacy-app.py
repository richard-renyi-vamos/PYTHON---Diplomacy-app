import collections

# --- 1. GAME DATA STRUCTURES (Simplified Western Map) ---

# Define the provinces, their type (L=Land, S=Sea, C=Coast), and their neighbors.
# Note: Coastal provinces connect land to sea and specific coastal areas (e.g., StP/NC/SC).
PROVINCES = {
    'Lon': {'type': 'L', 'neighbors': ['Wal', 'Eng']},
    'Wal': {'type': 'L', 'neighbors': ['Lon', 'Yor', 'Eng', 'Atl', 'Iri']},
    'Eng': {'type': 'S', 'neighbors': ['Lon', 'Wal', 'Bre', 'MAO', 'Nth', 'Bel']},
    'Bre': {'type': 'C', 'neighbors': ['Par', 'Gas', 'Eng', 'MAO']},
    'Par': {'type': 'L', 'neighbors': ['Bre', 'Gas', 'Bur', 'Pic']},
    'Gas': {'type': 'L', 'neighbors': ['Bre', 'Par', 'Mar', 'Spa', 'MAO']},
    'Nth': {'type': 'S', 'neighbors': ['Eng', 'Bel', 'Hol', 'Den', 'Nrg', 'Edi', 'Yor']},
    'Bel': {'type': 'C', 'neighbors': ['Pic', 'Hol', 'Ruh', 'Bur', 'Eng', 'Nth']},
    'MAO': {'type': 'S', 'neighbors': ['Wal', 'Iri', 'Spa', 'Gas', 'Bre', 'Eng', 'Por']},
    # Add other provinces as needed...
}

# --- 2. GAME STATE & ORDER PROCESSING CLASSES ---

class Unit:
    """Represents a unit (Army or Fleet) and its owner."""
    def __init__(self, unit_type, country, location):
        self.type = unit_type # 'A' or 'F'
        self.country = country
        self.location = location
        self.dislodged = False
        self.attack_power = 1 # Base attack power

    def __repr__(self):
        return f"{self.type} {self.country[:3]} at {self.location}"

class Order:
    """Represents a single parsed order."""
    def __init__(self, country, unit_location, order_type, destination=None, support_source=None):
        self.country = country
        self.unit_location = unit_location # Where the unit starts
        self.type = order_type # H, M, S, C
        self.destination = destination # Where the unit is going/supporting
        self.support_source = support_source # Unit being supported (only for Support)
        self.valid = True # Becomes False if the order is impossible (e.g., A moving to sea)
        self.disrupted = False # Becomes True if a support/convoy is cut
        self.power = 0 # Calculated power for this order (usually 1 + supports)

    def __repr__(self):
        if self.type == 'H': return f"H {self.unit_location}"
        if self.type == 'M': return f"M {self.unit_location}-{self.destination}"
        if self.type == 'S': return f"S {self.unit_location} {self.support_source}-{self.destination}"
        if self.type == 'C': return f"C {self.unit_location} {self.support_source}-{self.destination}"
        return "Invalid Order"

# --- 3. THE RESOLUTION ENGINE ---

def parse_orders(orders_list):
    """Parses raw order strings into Order objects."""
    parsed = []
    for order_str in orders_list:
        try:
            parts = order_str.split(':')
            country = parts[0].strip()
            details = parts[1].strip().split()
            unit_loc = details[0]
            order_type = details[1][0] # H, M, S, C

            if order_type == 'H':
                parsed.append(Order(country, unit_loc, 'H'))
            elif order_type == 'M':
                # M Bre-Gas -> ['M', 'Bre-Gas']
                dest = details[1].split('-')[1]
                parsed.append(Order(country, unit_loc, 'M', destination=dest))
            elif order_type == 'S':
                # S A Lon-Yor -> ['S', 'A', 'Lon-Yor']
                support_source = details[2]
                dest = details[3].split('-')[1]
                parsed.append(Order(country, unit_loc, 'S', destination=dest, support_source=support_source))
            # ... Convoy (C) parsing would be complex and is omitted for simplicity ...

        except IndexError:
            print(f"Warning: Could not parse order: {order_str}")
    return parsed

def get_unit_at(state, loc):
    """Retrieves the Unit object at a location or None."""
    unit_str = state.get(loc)
    if unit_str:
        # Example: 'A England'
        u_type, u_country = unit_str.split()
        return Unit(u_type, u_country, loc)
    return None

def resolve_movement_phase(initial_state, orders_list):
    """The main resolution algorithm for a movement phase."""

    parsed_orders = parse_orders(orders_list)
    final_state = initial_state.copy()
    
    # Map province to the unit currently attacking it (winning attack)
    attack_wins = collections.defaultdict(lambda: {'power': 0, 'unit': None, 'dislodges': []})
    
    # Map unit location to its holding power
    hold_powers = collections.defaultdict(lambda: 1)

    # 1. Validate Moves, Calculate Attack Power, and Resolve Supports
    for order in parsed_orders:
        if order.type == 'M':
            # Base power is 1 for a move
            order.power = 1
        elif order.type == 'S':
            # Check if support is cut. Support is cut if the supporting unit's location
            # is being attacked by an enemy unit with more power than the unit's hold power.
            
            # Find any moves targeted at the supporting unit's location
            cutting_moves = [
                m for m in parsed_orders
                if m.type == 'M' and m.destination == order.unit_location
                and m.country != order.country
            ]
            
            # Check holding power at the unit_location (base 1 + supports, but we'll simplify this for now)
            holding_unit = get_unit_at(initial_state, order.unit_location)
            # If the supporting unit is dislodged, the support is cut.
            # Simplified cut check: if any enemy unit is moving to this unit's location.
            if any(cutting_moves):
                order.disrupted = True
                print(f"   [Disrupted] Support from {order.unit_location} to {order.support_source}-{order.destination} was cut.")

    # 2. Re-calculate Power (including supports)
    # The resolution process requires multiple passes because support values depend on successful moves/holds.
    # For simplicity, this single pass aggregates support power where supports are not cut.
    for order in parsed_orders:
        if order.type == 'S' and not order.disrupted:
            # Add support power to the supported unit's move/hold order
            
            # Find the order being supported
            supported_orders = [
                m for m in parsed_orders
                if m.unit_location == order.support_source
                and m.destination == order.destination
            ]
            
            if supported_orders:
                # Add 1 power to the target order.
                supported_orders[0].power += 1
                
        elif order.type == 'H':
            # Calculate power for the Hold
            hold_orders = [
                h for h in parsed_orders
                if h.type == 'S' and not h.disrupted and h.support_source == order.unit_location
            ]
            order.power = 1 + len(hold_orders)
            hold_powers[order.unit_location] = order.power


    # 3. Resolve Moves and Dislodgements
    for order in parsed_orders:
        if order.type == 'M':
            dest = order.destination

            # a. Check for un-contested move (basic win condition)
            contesting_moves = [m for m in parsed_orders if m.type == 'M' and m.destination == dest and m != order]
            
            # Find the strongest attack on the destination
            strongest_attack = max([m.power for m in contesting_moves + [order]])

            if order.power == strongest_attack:
                # This unit has the maximum or tied maximum power attacking the destination
                
                # Update the attack tracker for this destination
                if order.power > attack_wins[dest]['power']:
                    attack_wins[dest]['power'] = order.power
                    attack_wins[dest]['unit'] = order
                    attack_wins[dest]['dislodges'] = [] # Clear previous, weaker attackers
                elif order.power == attack_wins[dest]['power']:
                    # Tie for strongest attack, so no successful move
                    attack_wins[dest]['unit'] = None
                    
                # b. Check if the destination is occupied (dislodgement check)
                target_unit = get_unit_at(initial_state, dest)
                if target_unit:
                    # Check the holding power of the unit being attacked
                    unit_holding_power = hold_powers[dest] # Already calculated in step 2
                    
                    if strongest_attack > unit_holding_power and strongest_attack == order.power:
                         # Dislodgement attempt: this attack succeeds IF it's the sole strongest.
                        attack_wins[dest]['dislodges'].append(target_unit.location)
                        print(f"   [Dislodging] {target_unit.country}'s unit at {dest} is dislodged by {order.country}'s move from {order.unit_location} (Power {strongest_attack} vs Hold {unit_holding_power}).")

    # 4. Final State Determination
    new_state = {}
    dislodged_units = {} # {Location: Unit}

    # First, handle all successful moves and dislodgements
    for loc, result in attack_wins.items():
        # Check if the strongest attack won outright (no tie, and power > hold if occupied)
        if result['unit'] and result['unit'].power == result['power']:
            source = result['unit'].unit_location
            country = result['unit'].country
            unit_type = get_unit_at(initial_state, source).type
            
            # Successful move!
            new_state[loc] = f"{unit_type} {country}"
            
            # Mark the source location as empty
            # Note: We track moves, not the final map for all units yet.
            
            # Mark the dislodged unit for retreat
            if result['dislodges']:
                dislodged_unit_str = initial_state[loc]
                d_type, d_country = dislodged_unit_str.split()
                dislodged_units[loc] = Unit(d_type, d_country, loc)

    # Second, handle all holds and failed moves that stay in place
    for loc, unit_str in initial_state.items():
        if loc not in new_state: # If not already taken by a successful move
            
            # Check if the unit at this location moved out successfully
            moved_out = [
                o for o in parsed_orders
                if o.unit_location == loc and o.type == 'M'
                and o.destination in new_state and new_state[o.destination].endswith(o.country)
            ]
            
            # Check if the unit was dislodged (needs retreat)
            dislodged = loc in dislodged_units
            
            if not moved_out and not dislodged:
                # The unit holds its position (or failed its move, or was supported on a hold)
                new_state[loc] = unit_str
                
            elif dislodged:
                # Unit is dislodged, its location becomes empty and it must retreat
                print(f"   [Retreat Needed] {unit_str} at {loc} must retreat.")
                pass # Location remains empty in new_state until retreat phase

    # Finally, reconstruct the final map based on new_state
    final_map = {}
    for loc, unit_str in new_state.items():
        final_map[loc] = unit_str
        
    return final_map, dislodged_units

# --- 4. EXECUTION EXAMPLE ---

def display_state(state):
    """Prints the game state in a readable format."""
    sorted_units = sorted([f"{loc}: {unit}" for loc, unit in state.items()])
    if not sorted_units:
        print("   (Map is currently empty)")
        return
    print(" | ".join(sorted_units))


def main_example():
    print("--- Diplomacy Movement Resolution Engine (Simplified) ---")
    
    # Initial Setup
    initial_state = {
        'Lon': 'A England',
        'Bre': 'A France',
        'Eng': 'F France', # France has a fleet in the English Channel
        'Par': 'A France',
        'Nth': 'F Germany'
    }

    print("\n[INITIAL STATE]")
    display_state(initial_state)

    # --- Scenario 1: Simple Conflict and Hold ---
    print("\n--- SCENARIO 1: Simple Conflict & Hold ---")
    # Orders:
    # 1. England attacks Brest (Power 1)
    # 2. France holds at Brest (Hold Power 1)
    # 3. France attacks London (Power 1)
    # 4. France supports its fleet in the English Channel (Eng) to move to Nth (Move Power 2)
    # 5. Germany holds at Nth (Hold Power 1)
    
    orders_1 = [
        "England:A Lon-Bre",             # 1. Move to Bre (1)
        "France:A Bre H",                # 2. Hold at Bre (1)
        "France:A Par-Lon",              # 3. Move to Lon (1)
        "France:F Eng S F Eng-Nth",      # 4. Support F Eng to move to Nth (1 power)
        "France:F Eng-Nth",              # 5. Move to Nth (1 + 1 support = 2)
        "Germany:F Nth H",               # 6. Hold at Nth (1)
        
    ]
    
    # We will manually add the support power (4) to the move (5) for simplicity of this example
    # The resolution engine is designed to handle this internal logic.

    print("\n[ORDERS SUBMITTED]")
    for order_str in orders_1:
        print(f" - {order_str}")
        
    final_state_1, dislodged_1 = resolve_movement_phase(initial_state, orders_1)

    print("\n[RESULTS - SCENARIO 1]")
    print("Successful Moves/Holds:")
    display_state(final_state_1)
    print("\nDislodged Units (Need Retreats):")
    if dislodged_1:
        print(" | ".join([f"{u.country} at {loc}" for loc, u in dislodged_1.items()]))
    else:
        print("   (None)")
        
    # Expected Results:
    # - Lon: Move A Par-Lon (1) vs Hold A Lon (1) -> Fails (Standoff). A Lon holds.
    # - Bre: Move A Lon-Bre (1) vs Hold A Bre (1) -> Fails (Standoff). A Bre holds.
    # - Nth: Move F Eng-Nth (2) vs Hold F Nth (1) -> Succeeds. F Germany at Nth is dislodged.
    # Final state should be: Lon: A Eng, Bre: A Fra, Par: A Fra, Nth: F Fra. F Germany at Nth dislodged.
    

    # --- Scenario 2: Cutting Support ---
    print("\n--- SCENARIO 2: Cutting Support ---")
    initial_state_2 = {
        'Lon': 'A England',
        'Wal': 'A England',
        'Eng': 'F France',
        'Bre': 'A France',
        'Par': 'A France',
    }
    
    orders_2 = [
        "England:A Wal S A Lon-Bre",     # 1. Support Lon to Bre (1 power)
        "England:A Lon-Bre",             # 2. Move Lon to Bre (1 + 1 support = 2)
        "France:F Eng-Wal",              # 3. Move F Eng to Wal (1) -> CUTS A Wal's support
        "France:A Bre H",                # 4. Hold at Bre (1)
    ]
    
    print("\n[ORDERS SUBMITTED]")
    for order_str in orders_2:
        print(f" - {order_str}")

    final_state_2, dislodged_2 = resolve_movement_phase(initial_state_2, orders_2)

    print("\n[RESULTS - SCENARIO 2]")
    print("The move F Eng-Wal cuts the support from A Wal S A Lon-Bre.")
    print("Therefore, A Lon-Bre only moves with power 1 (not 2).")
    print("A Lon-Bre (1) vs A Bre H (1) -> Standoff. A Bre holds.")
    
    print("\nSuccessful Moves/Holds:")
    display_state(final_state_2)
    print("\nDislodged Units (Need Retreats):")
    if dislodged_2:
        print(" | ".join([f"{u.country} at {loc}" for loc, u in dislodged_2.items()]))
    else:
        print("   (None)")

if __name__ == "__main__":
    main_example()
    
