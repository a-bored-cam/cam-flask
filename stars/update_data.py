import requests
import json
import math
import csv
import os


def get_target_star_data():
    hwc_path = os.path.join('stars', 'hwc_table_all.csv')
    habitable_exos = []
    all_host_names = []
    with open(hwc_path, 'r') as csvfile:
        csv_reader = csv.reader(csvfile)
        for row in csv_reader:
            if row[0] == 'Name':
                continue

            host_name = row[0][:-2]
            if host_name not in all_host_names:
                all_host_names.append(host_name)

            habitable_exo = {
                'name': row[0],
                'esi': row[10]
            }
            habitable_exos.append(habitable_exo)

    print(f'Total Stars (ideal): {len(all_host_names)}')
    print(f'Total Exos (ideal): {len(habitable_exos)}')

    return all_host_names, habitable_exos



def fetch_exoplanet_data(star_names):
    """Fetches system data from the NASA Exoplanet Archive TAP API."""
    url = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"

    # star_names = ["Teegarden's Star"]

    # Format the list of stars for the SQL 'IN' clause: 'Star 1', 'Star 2'
    # Updated line: This replaces any single apostrophe with TWO single apostrophes
    # before wrapping the whole thing in the outer single quotes for the SQL query.
    clean_stars = []
    for star in star_names:
        # Escape the SQL quote
        escaped_star = star.replace("'", "''")
        clean_stars.append(f"'{escaped_star}'")
        
    stars_formatted = ", ".join(clean_stars)
    
    # Query the 'pscomppars' (Planetary Systems Composite Parameters) table
    query = f"""
        SELECT 
            pl_name, hostname, sy_pnum, 
            st_rad, st_teff, 
            pl_rade, pl_masse, 
            pl_orbsmax, pl_orbeccen, pl_orbincl, pl_orbper
        FROM pscomppars 
        WHERE hostname IN ({stars_formatted})
    """

    print(query)
    
    print("Fetching data from NASA Exoplanet Archive...")
    response = requests.get(url, params={"query": query, "format": "json"})
    response.raise_for_status()
    return response.json()

def process_for_threejs(raw_data, habitable_exo_data):
    """
    Transforms the raw NASA data into a nested dictionary with 
    Three.js-friendly units and visual parameters.
    """
    # --- SCALING FACTORS FOR 3D VISUALIZATION ---
    # Real space is too empty. We must exaggerate sizes relative to distances.
    AU_TO_TJU = 20.0          # 1 AU (Distance) = 20 Three.js units
    RSUN_TO_TJU = 2.0         # 1 Solar Radius (Star Size) = 2 Three.js units
    REARTH_TO_TJU = 0.1       # 1 Earth Radius (Planet Size) = 0.1 Three.js units

    total_stars = 0
    total_exos = 0
    
    systems = {}
    
    for row in raw_data:
        host = row.get("hostname")
        if host not in systems:
            # Initialize the host star data
            systems[host] = {
                "star": {
                    "name": host,
                    "num_planets": row.get("sy_pnum"),
                    "radius_tju": (row.get("st_rad") or 1.0) * RSUN_TO_TJU,
                    "temperature_k": row.get("st_teff") or 5778, 
                    "color_hex": get_star_color(row.get("st_teff"))
                },
                "planets": []
            }
            print(f'New Star: {host}')
            total_stars += 1
            
        # Handle missing orbital data gracefully
        a_au = row.get("pl_orbsmax") or estimate_semi_major_axis(row)
        eccentricity = row.get("pl_orbeccen") or 0.0
        inclination_deg = row.get("pl_orbincl") or 90.0
        
        # Package the planet data
        planet = {
            "name": row.get("pl_name"),
            "radius_tju": (row.get("pl_rade") or 1.0) * REARTH_TO_TJU,
            "mass_earth": row.get("pl_masse"), # Good for UI popups
            
            # Orbital parameters converted exactly for Three.js Math
            "orbit": {
                "semi_major_axis_tju": a_au * AU_TO_TJU,
                "eccentricity": eccentricity,
                "inclination_rad": math.radians(inclination_deg), # Three.js uses radians
                "period_days": row.get("pl_orbper") or 365.25
            },
            "esi": get_esi_from_exo_name(row.get("pl_name"), habitable_exo_data)
        }
        # print(f'New Exoplanet: {planet['name']}')
        total_exos += 1
        systems[host]["planets"].append(planet)

    print(f'Total Stars: {total_stars}')
    print(f'Total Exos: {total_exos}')
        
    return systems

def get_star_color(teff):
    """Approximates a star's hex color based on its Effective Temperature (Kelvin)."""
    if not teff: return "#fff4ea" # Default to Sun-like yellow
    if teff > 30000: return "#9bb0ff"
    if teff > 10000: return "#aabfff"
    if teff > 7500:  return "#cad7ff"
    if teff > 6000:  return "#f8f7ff"
    if teff > 5200:  return "#fff4ea"
    if teff > 3700:  return "#ffd2a1"
    return "#ffcc6f"

def estimate_semi_major_axis(row):
    """If distance is missing, estimate via Kepler's 3rd Law using orbital period."""
    period = row.get("pl_orbper")
    if period:
        # Simplified: a^3 = P^2 (assuming star mass is roughly 1 Solar Mass)
        period_years = period / 365.25
        return period_years ** (2.0 / 3.0)
    return 1.0 # Fallback 

def get_esi_from_exo_name(exo_name, habitable_exo_data):
    for exo_data in habitable_exo_data:
        if exo_data['name'] == exo_name:
            return float(exo_data['esi'])
        
    return 0.0



# --- MAIN EXECUTION ---
if __name__ == "__main__":
    target_stars, habitable_exo_data = get_target_star_data()

    raw_nasa_data = fetch_exoplanet_data(target_stars)
    processed_data = process_for_threejs(raw_nasa_data, habitable_exo_data)
    
    # Save to your Flask 'static' folder so the frontend can easily fetch it
    output_path = "stars/systems_data.json"
    with open(output_path, "w") as f:
        json.dump(processed_data, f, indent=4)
        
    print(f"Successfully generated {output_path}!")