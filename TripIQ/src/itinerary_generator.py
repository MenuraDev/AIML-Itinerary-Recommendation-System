"""
TripIQ Itinerary Generation Engine
Phase 2: Core Algorithm for Automated Day-by-Day Travel Plan Creation
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional
import pickle
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta


@dataclass
class TravelPreference:
    """User travel preferences"""
    categories: List[str]  # e.g., ['Beach', 'Nature', 'History']
    provinces: List[str]   # e.g., ['Southern', 'Central']
    trip_duration_days: int
    daily_start_hour: int = 9
    daily_end_hour: int = 17
    pace: str = 'moderate'  # 'relaxed', 'moderate', 'fast'
    max_daily_travel_distance: float = 150.0  # km
    avoid_terrain: List[str] = None
    
    def __post_init__(self):
        if self.avoid_terrain is None:
            self.avoid_terrain = []


@dataclass
class DailyItinerary:
    """Single day itinerary"""
    day_number: int
    places: List[Dict]
    total_travel_distance: float
    total_visit_time: float
    start_location: str
    end_location: str
    estimated_start_time: str
    estimated_end_time: str


@dataclass
class CompleteItinerary:
    """Complete multi-day itinerary"""
    user_preferences: Dict
    days: List[DailyItinerary]
    total_distance: float
    total_places: int
    clusters_visited: List[int]
    summary: Dict


class ItineraryGenerator:
    """Core engine for generating optimized travel itineraries"""
    
    def __init__(self, 
                 locations_path: str = 'processed/processed_locations.csv',
                 distance_matrix_path: str = 'processed/distance_matrix.npy',
                 cluster_model_path: str = 'processed/cluster_model.pkl'):
        
        print("Loading TripIQ data...")
        self.locations = pd.read_csv(locations_path)
        self.distance_matrix = np.load(distance_matrix_path)
        
        with open(cluster_model_path, 'rb') as f:
            self.cluster_model = pickle.load(f)
            
        # Pace multipliers (hours per activity)
        self.pace_multipliers = {
            'relaxed': 1.5,
            'moderate': 1.0,
            'fast': 0.7
        }
        
        print(f"✓ Loaded {len(self.locations)} locations")
        print(f"✓ Distance matrix: {self.distance_matrix.shape}")
        print(f"✓ Ready to generate itineraries")
    
    def filter_locations(self, preferences: TravelPreference) -> pd.DataFrame:
        """Filter locations based on user preferences"""
        filtered = self.locations.copy()
        
        # Filter by preferred categories
        if preferences.categories:
            filtered = filtered[filtered['Category'].isin(preferences.categories)]
            print(f"  After category filter: {len(filtered)} locations")
        
        # Filter by preferred provinces
        if preferences.provinces:
            filtered = filtered[filtered['Province'].isin(preferences.provinces)]
            print(f"  After province filter: {len(filtered)} locations")
        
        # Filter by terrain to avoid
        if preferences.avoid_terrain:
            filtered = filtered[~filtered['Terrain_Type'].isin(preferences.avoid_terrain)]
            print(f"  After terrain filter: {len(filtered)} locations")
        
        # Remove locations with very low ratings
        filtered = filtered[filtered['Rating'] >= 4.0]
        
        return filtered.reset_index(drop=True)
    
    def select_optimal_clusters(self, 
                                filtered_locations: pd.DataFrame,
                                num_days: int) -> List[int]:
        """Select best clusters to visit based on trip duration"""
        # Group by cluster and calculate metrics
        cluster_stats = filtered_locations.groupby('optimized_cluster').agg({
            'Place_Name': 'count',
            'Rating': 'mean',
            'priority_score': 'mean',
            'Latitude': 'first',
            'Longitude': 'first',
            'real_distance_from_start': 'mean'
        }).rename(columns={'Place_Name': 'attraction_count', 
                          'Rating': 'avg_rating',
                          'priority_score': 'avg_priority'})
        
        # Score clusters: balance between attraction count and quality
        cluster_stats['cluster_score'] = (
            cluster_stats['attraction_count'] * 0.4 +
            cluster_stats['avg_rating'] * 10 * 0.3 +
            cluster_stats['avg_priority'] * 0.3
        )
        
        # Calculate ideal number of clusters (1-2 per day)
        target_clusters = min(num_days * 2, len(cluster_stats))
        
        # Select top clusters
        selected = cluster_stats.nlargest(target_clusters, 'cluster_score')
        
        print(f"  Selected {len(selected)} clusters from {len(cluster_stats)} available")
        print(f"  Cluster IDs: {list(selected.index)}")
        
        return list(selected.index)
    
    def allocate_places_to_days(self,
                               filtered_locations: pd.DataFrame,
                               selected_clusters: List[int],
                               num_days: int,
                               pace: str) -> List[List[Dict]]:
        """Distribute places across days based on time constraints"""
        pace_mult = self.pace_multipliers.get(pace, 1.0)
        daily_available_hours = 8 * pace_mult  # Base 8 hours, adjusted by pace
        
        # Get locations in selected clusters
        cluster_locations = filtered_locations[
            filtered_locations['optimized_cluster'].isin(selected_clusters)
        ].copy()
        
        # Sort by priority within each cluster
        daily_allocations = [[] for _ in range(num_days)]
        
        # Distribute clusters across days
        clusters_per_day = max(1, len(selected_clusters) // num_days)
        
        day_idx = 0
        for cluster_id in selected_clusters:
            cluster_places = cluster_locations[
                cluster_locations['optimized_cluster'] == cluster_id
            ].sort_values('priority_score', ascending=False)
            
            current_day_time = 0
            for _, place in cluster_places.iterrows():
                visit_time = place['Time_Needed (H)'] * pace_mult
                
                # Add travel time estimate (average 30 min between nearby places)
                travel_time = 0.5
                
                total_time = visit_time + travel_time
                
                if current_day_time + total_time <= daily_available_hours:
                    daily_allocations[day_idx].append(place.to_dict())
                    current_day_time += total_time
                else:
                    # Move to next day
                    day_idx = (day_idx + 1) % num_days
                    daily_allocations[day_idx].append(place.to_dict())
                    current_day_time = total_time
            
            day_idx = (day_idx + 1) % num_days
        
        # Remove empty days
        daily_allocations = [day for day in daily_allocations if day]
        
        return daily_allocations
    
    def optimize_daily_route(self, 
                            places: List[Dict],
                            day_idx: int) -> List[Dict]:
        """Optimize visiting order using nearest neighbor heuristic"""
        if len(places) <= 1:
            return places
        
        # Get indices in original dataset
        place_indices = []
        for place in places:
            idx = self.locations[self.locations['Place_ID'] == place['Place_ID']].index
            if len(idx) > 0:
                place_indices.append(idx[0])
        
        if len(place_indices) < 2:
            return places
        
        # Nearest neighbor algorithm
        visited = [0]  # Start with first place
        unvisited = list(range(1, len(place_indices)))
        
        while unvisited:
            last_visited = visited[-1]
            nearest = None
            min_dist = float('inf')
            
            for candidate in unvisited:
                dist = self.distance_matrix[place_indices[last_visited], 
                                           place_indices[candidate]]
                if dist < min_dist:
                    min_dist = dist
                    nearest = candidate
            
            visited.append(nearest)
            unvisited.remove(nearest)
        
        # Reorder places
        optimized = [places[i] for i in visited]
        
        # Add travel distances between consecutive places
        for i in range(len(optimized) - 1):
            idx1 = self.locations[self.locations['Place_ID'] == optimized[i]['Place_ID']].index[0]
            idx2 = self.locations[self.locations['Place_ID'] == optimized[i+1]['Place_ID']].index[0]
            optimized[i]['travel_to_next_km'] = float(self.distance_matrix[idx1, idx2])
        
        optimized[-1]['travel_to_next_km'] = 0.0
        
        return optimized
    
    def build_daily_schedule(self,
                            places: List[Dict],
                            day_number: int,
                            start_hour: int = 9) -> DailyItinerary:
        """Create detailed hourly schedule for a day"""
        scheduled_places = []
        current_time = datetime(2024, 1, 1, start_hour, 0)  # Arbitrary date
        
        for i, place in enumerate(places):
            # Add travel time from previous location
            if i > 0:
                travel_km = place.get('travel_to_next_km', 0)
                travel_time_min = int((travel_km / 40) * 60)  # Assume 40 km/h average
                current_time += timedelta(minutes=max(15, travel_time_min))
            
            start_time = current_time.strftime('%H:%M')
            
            # Calculate end time
            visit_minutes = int(place['Time_Needed (H)'] * 60)
            end_time_dt = current_time + timedelta(minutes=visit_minutes)
            end_time = end_time_dt.strftime('%H:%M')
            
            scheduled_place = {
                'place_id': place['Place_ID'],
                'name': place['Place_Name'],
                'category': place['Category'],
                'rating': place['Rating'],
                'start_time': start_time,
                'end_time': end_time,
                'duration_hours': place['Time_Needed (H)'],
                'city': place['City'],
                'latitude': place['Latitude'],
                'longitude': place['Longitude'],
                'terrain': place['Terrain_Type'],
                'travel_to_next_km': round(place.get('travel_to_next_km', 0), 2)
            }
            scheduled_places.append(scheduled_place)
            
            current_time = end_time_dt
        
        # Calculate totals
        total_distance = sum(p.get('travel_to_next_km', 0) for p in places)
        total_visit_time = sum(p['Time_Needed (H)'] for p in places)
        
        return DailyItinerary(
            day_number=day_number,
            places=scheduled_places,
            total_travel_distance=round(total_distance, 2),
            total_visit_time=round(total_visit_time, 2),
            start_location=scheduled_places[0]['name'] if scheduled_places else '',
            end_location=scheduled_places[-1]['name'] if scheduled_places else '',
            estimated_start_time=scheduled_places[0]['start_time'] if scheduled_places else '',
            estimated_end_time=scheduled_places[-1]['end_time'] if scheduled_places else ''
        )
    
    def generate_itinerary(self, preferences: TravelPreference) -> CompleteItinerary:
        """Main method to generate complete itinerary"""
        print(f"\n{'='*60}")
        print(f"Generating TripIQ Itinerary")
        print(f"{'='*60}")
        print(f"Duration: {preferences.trip_duration_days} days")
        print(f"Categories: {preferences.categories}")
        print(f"Pace: {preferences.pace}")
        print(f"{'='*60}\n")
        
        # Step 1: Filter locations
        print("Step 1: Filtering locations...")
        filtered = self.filter_locations(preferences)
        
        if len(filtered) == 0:
            raise ValueError("No locations match your preferences. Try broadening your criteria.")
        
        # Step 2: Select optimal clusters
        print("\nStep 2: Selecting optimal clusters...")
        selected_clusters = self.select_optimal_clusters(
            filtered, 
            preferences.trip_duration_days
        )
        
        # Step 3: Allocate places to days
        print("\nStep 3: Allocating places to days...")
        daily_allocations = self.allocate_places_to_days(
            filtered,
            selected_clusters,
            preferences.trip_duration_days,
            preferences.pace
        )
        
        # Step 4: Optimize routes and build schedules
        print("\nStep 4: Optimizing routes and building schedules...")
        daily_itineraries = []
        
        for day_idx, places in enumerate(daily_allocations, 1):
            if not places:
                continue
                
            # Optimize visiting order
            optimized_places = self.optimize_daily_route(places, day_idx)
            
            # Build detailed schedule
            daily_schedule = self.build_daily_schedule(
                optimized_places,
                day_idx,
                preferences.daily_start_hour
            )
            daily_itineraries.append(daily_schedule)
            
            print(f"  Day {day_idx}: {len(optimized_places)} places, "
                  f"{daily_schedule.total_travel_distance:.1f}km travel")
        
        # Step 5: Create complete itinerary
        total_distance = sum(d.total_travel_distance for d in daily_itineraries)
        total_places = sum(len(d.places) for d in daily_itineraries)
        clusters_visited = list(set([
            self.locations[self.locations['Place_ID'] == p['place_id']]['optimized_cluster'].values[0]
            for d in daily_itineraries
            for p in d.places
        ]))
        
        summary = {
            'total_days': len(daily_itineraries),
            'total_places': total_places,
            'total_distance_km': round(total_distance, 2),
            'avg_places_per_day': round(total_places / len(daily_itineraries), 1),
            'avg_daily_distance_km': round(total_distance / len(daily_itineraries), 2),
            'pace': preferences.pace,
            'categories_covered': list(set([p['category'] for d in daily_itineraries for p in d.places]))
        }
        
        complete = CompleteItinerary(
            user_preferences=asdict(preferences),
            days=daily_itineraries,
            total_distance=round(total_distance, 2),
            total_places=total_places,
            clusters_visited=clusters_visited,
            summary=summary
        )
        
        print(f"\n{'='*60}")
        print(f"✅ Itinerary Generated Successfully!")
        print(f"{'='*60}")
        print(f"📍 Total Places: {total_places}")
        print(f"🚗 Total Distance: {total_distance:.1f} km")
        print(f"📅 Days: {len(daily_itineraries)}")
        print(f"⚡ Pace: {preferences.pace}")
        print(f"{'='*60}\n")
        
        return complete
    
    def itinerary_to_dict(self, itinerary: CompleteItinerary) -> Dict:
        """Convert itinerary to dictionary for JSON serialization"""
        return {
            'user_preferences': itinerary.user_preferences,
            'days': [asdict(day) for day in itinerary.days],
            'total_distance': itinerary.total_distance,
            'total_places': itinerary.total_places,
            'clusters_visited': itinerary.clusters_visited,
            'summary': itinerary.summary
        }


# Example usage
if __name__ == "__main__":
    # Initialize generator
    generator = ItineraryGenerator()
    
    # Create sample preferences
    prefs = TravelPreference(
        categories=['Beach', 'Nature', 'History'],
        provinces=['Southern', 'Central'],
        trip_duration_days=5,
        pace='moderate',
        daily_start_hour=9,
        daily_end_hour=17
    )
    
    # Generate itinerary
    itinerary = generator.generate_itinerary(prefs)
    
    # Display results
    print("\n📋 ITINERARY SUMMARY:")
    print(f"  Duration: {itinerary.summary['total_days']} days")
    print(f"  Places: {itinerary.summary['total_places']}")
    print(f"  Distance: {itinerary.summary['total_distance_km']} km")
    print(f"  Categories: {', '.join(itinerary.summary['categories_covered'])}")
    
    print("\n📅 DAY-BY-DAY BREAKDOWN:")
    for day in itinerary.days:
        print(f"\n  Day {day.day_number}:")
        print(f"    🕐 {day.estimated_start_time} - {day.estimated_end_time}")
        print(f"    📍 {len(day.places)} places")
        print(f"    🚗 {day.total_travel_distance} km travel")
        print(f"    Places:")
        for place in day.places:
            print(f"      • {place['name']} ({place['start_time']}-{place['end_time']})")
