"""
TripIQ Demo Script
Showcases different itinerary generation scenarios
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.itinerary_generator import ItineraryGenerator, TravelPreference
import json


def print_itinerary_summary(itinerary, title):
    """Print formatted itinerary summary"""
    print(f"\n{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}")
    
    summary = itinerary.summary
    print(f"\n📊 TRIP OVERVIEW:")
    print(f"   Duration: {summary['total_days']} days")
    print(f"   Total Places: {summary['total_places']}")
    print(f"   Total Distance: {summary['total_distance_km']:.1f} km")
    print(f"   Avg Places/Day: {summary['avg_places_per_day']:.1f}")
    print(f"   Avg Distance/Day: {summary['avg_daily_distance_km']:.1f} km")
    print(f"   Pace: {summary['pace']}")
    print(f"   Categories: {', '.join(summary['categories_covered'])}")
    
    print(f"\n📅 DAY-BY-DAY BREAKDOWN:")
    for day in itinerary.days:
        print(f"\n   ┌─ Day {day.day_number} " + "─"*50)
        print(f"   │ ⏰ {day.estimated_start_time} - {day.estimated_end_time}")
        print(f"   │ 📍 {len(day.places)} places")
        print(f"   │ 🚗 {day.total_travel_distance:.1f} km travel")
        print(f"   │")
        print(f"   │ Places to visit:")
        for i, place in enumerate(day.places, 1):
            print(f"   │   {i}. {place['name']}")
            print(f"   │      ⏱️  {place['start_time']}-{place['end_time']} ({place['duration_hours']}h)")
            print(f"   │      🏷️  {place['category']} | ⭐ {place['rating']} | 📍 {place['city']}")
            if place.get('travel_to_next_km', 0) > 0:
                print(f"   │      🚗 {place['travel_to_next_km']:.1f}km to next")
        print(f"   └" + "─"*59)
    
    print(f"\n{'='*70}\n")


def main():
    print("\n" + "="*70)
    print("     TripIQ - AI Travel Itinerary Generator Demo")
    print("="*70)
    
    # Initialize generator
    generator = ItineraryGenerator()
    
    # Scenario 1: Beach & Relaxation (5 days)
    print("\n\n🏖️  SCENARIO 1: Beach Lover's Paradise")
    prefs1 = TravelPreference(
        categories=['Beach', 'Relax'],
        provinces=['Southern', 'Eastern'],
        trip_duration_days=5,
        pace='relaxed',
        daily_start_hour=9
    )
    itinerary1 = generator.generate_itinerary(prefs1)
    print_itinerary_summary(itinerary1, "BEACH LOVER'S PARADISE - 5 Days Relaxed")
    
    # Scenario 2: Cultural Heritage (3 days)
    print("\n\n🏛️  SCENARIO 2: Cultural Heritage Tour")
    prefs2 = TravelPreference(
        categories=['History', 'Religious', 'Museum'],
        provinces=['Central', 'North Central', 'Northern'],
        trip_duration_days=3,
        pace='moderate',
        daily_start_hour=8
    )
    itinerary2 = generator.generate_itinerary(prefs2)
    print_itinerary_summary(itinerary2, "CULTURAL HERITAGE TOUR - 3 Days Moderate")
    
    # Scenario 3: Adventure & Nature (4 days)
    print("\n\n🏔️  SCENARIO 3: Adventure & Nature Explorer")
    prefs3 = TravelPreference(
        categories=['Nature', 'Hiking', 'Adventure'],
        provinces=['Central', 'Sabaragamuwa', 'Uva'],
        trip_duration_days=4,
        pace='fast',
        daily_start_hour=7
    )
    itinerary3 = generator.generate_itinerary(prefs3)
    print_itinerary_summary(itinerary3, "ADVENTURE & NATURE - 4 Days Fast Pace")
    
    # Scenario 4: Family Friendly Mix (6 days)
    print("\n\n👨‍👩‍👧‍👦  SCENARIO 4: Family Friendly Grand Tour")
    prefs4 = TravelPreference(
        categories=['Nature', 'Beach', 'Park', 'Relax'],
        provinces=['Western', 'Southern', 'Central'],
        trip_duration_days=6,
        pace='moderate',
        daily_start_hour=9,
        avoid_terrain=['Off-Road', 'Hilly']
    )
    itinerary4 = generator.generate_itinerary(prefs4)
    print_itinerary_summary(itinerary4, "FAMILY FRIENDLY GRAND TOUR - 6 Days")
    
    # Export one itinerary as JSON example
    print("\n\n💾 EXPORTING SAMPLE ITINERARY AS JSON...")
    sample_output = generator.itinerary_to_dict(itinerary1)
    
    with open('sample_itinerary.json', 'w') as f:
        json.dump(sample_output, f, indent=2)
    
    print(f"✅ Saved to: sample_itinerary.json")
    print(f"   File size: {len(json.dumps(sample_output))} bytes")
    
    print("\n" + "="*70)
    print("  Demo Complete!")
    print("="*70)
    print("\n✨ Key Features Demonstrated:")
    print("   ✓ Multi-day itinerary generation")
    print("   ✓ Category-based filtering")
    print("   ✓ Province-specific planning")
    print("   ✓ Pace adjustments (relaxed/moderate/fast)")
    print("   ✓ Custom start times")
    print("   ✓ Terrain avoidance")
    print("   ✓ Route optimization")
    print("   ✓ Time scheduling with travel buffers")
    print("   ✓ JSON export capability")
    print("\n🚀 Ready for Phase 3: Backend API Development!\n")


if __name__ == "__main__":
    main()
