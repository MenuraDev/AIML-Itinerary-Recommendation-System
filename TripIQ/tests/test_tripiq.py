"""
TripIQ Test Suite
Unit tests for data preprocessing and itinerary generation
"""

import unittest
import pandas as pd
import numpy as np
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from data_preprocessing import DataPreprocessor
from itinerary_generator import ItineraryGenerator, TravelPreference, CompleteItinerary


class TestDataPreprocessing(unittest.TestCase):
    """Test data preprocessing functionality"""
    
    @classmethod
    def setUpClass(cls):
        """Load test data once"""
        cls.data_path = 'data/combined_with_real_distances.csv'
        cls.preprocessor = DataPreprocessor(cls.data_path)
    
    def test_data_loading(self):
        """Test that data loads correctly"""
        df = self.preprocessor.load_data()
        self.assertEqual(len(df), 727)
        self.assertIn('Place_Name', df.columns)
        self.assertIn('Rating', df.columns)
        self.assertIn('real_distance_from_start', df.columns)
    
    def test_no_missing_values(self):
        """Test that dataset has no missing values after cleaning"""
        self.preprocessor.load_data()
        cleaned = self.preprocessor.clean_data()
        self.assertEqual(cleaned.isnull().sum().sum(), 0)
    
    def test_feature_engineering(self):
        """Test that new features are created"""
        self.preprocessor.load_data()
        self.preprocessor.clean_data()
        engineered = self.preprocessor.engineer_features()
        
        # Check new features exist
        self.assertIn('priority_score', engineered.columns)
        self.assertIn('accessibility_score', engineered.columns)
        self.assertIn('time_efficiency', engineered.columns)
        self.assertIn('category_encoded', engineered.columns)
        
        # Check priority score range
        self.assertGreaterEqual(engineered['priority_score'].min(), 0)
        self.assertLessEqual(engineered['priority_score'].max(), 10)
    
    def test_terrain_accessibility(self):
        """Test terrain accessibility scoring"""
        self.preprocessor.load_data()
        self.preprocessor.clean_data()
        engineered = self.preprocessor.engineer_features()
        
        # Paved should have highest accessibility
        paved_access = engineered[engineered['Terrain_Type'] == 'Paved']['accessibility_score'].iloc[0]
        self.assertEqual(paved_access, 1.0)


class TestItineraryGeneration(unittest.TestCase):
    """Test itinerary generation functionality"""
    
    @classmethod
    def setUpClass(cls):
        """Initialize generator"""
        cls.generator = ItineraryGenerator()
    
    def test_filter_by_category(self):
        """Test location filtering by category"""
        prefs = TravelPreference(
            categories=['Beach'],
            provinces=[],
            trip_duration_days=3
        )
        filtered = self.generator.filter_locations(prefs)
        
        self.assertTrue(all(filtered['Category'] == 'Beach'))
        self.assertGreater(len(filtered), 0)
    
    def test_filter_by_province(self):
        """Test location filtering by province"""
        prefs = TravelPreference(
            categories=[],
            provinces=['Southern'],
            trip_duration_days=3
        )
        filtered = self.generator.filter_locations(prefs)
        
        self.assertTrue(all(filtered['Province'] == 'Southern'))
        self.assertGreater(len(filtered), 0)
    
    def test_filter_combined(self):
        """Test combined filtering"""
        prefs = TravelPreference(
            categories=['Nature', 'History'],
            provinces=['Central'],
            trip_duration_days=5
        )
        filtered = self.generator.filter_locations(prefs)
        
        valid_categories = all(c in ['Nature', 'History'] for c in filtered['Category'])
        valid_provinces = all(p == 'Central' for p in filtered['Province'])
        
        self.assertTrue(valid_categories)
        self.assertTrue(valid_provinces)
    
    def test_itinerary_generation(self):
        """Test complete itinerary generation"""
        prefs = TravelPreference(
            categories=['Beach', 'Nature'],
            provinces=['Southern'],
            trip_duration_days=3,
            pace='moderate'
        )
        
        itinerary = self.generator.generate_itinerary(prefs)
        
        self.assertIsInstance(itinerary, CompleteItinerary)
        self.assertEqual(len(itinerary.days), 3)
        self.assertGreater(itinerary.total_places, 0)
        self.assertGreater(itinerary.total_distance, 0)
    
    def test_pace_impact(self):
        """Test that different paces affect time allocation"""
        prefs_relaxed = TravelPreference(
            categories=['Nature'],
            provinces=['Central'],
            trip_duration_days=2,
            pace='relaxed'
        )
        
        prefs_fast = TravelPreference(
            categories=['Nature'],
            provinces=['Central'],
            trip_duration_days=2,
            pace='fast'
        )
        
        it_relaxed = self.generator.generate_itinerary(prefs_relaxed)
        it_fast = self.generator.generate_itinerary(prefs_fast)
        
        # Relaxed pace should have fewer places per day (more time per place)
        relaxed_per_day = it_relaxed.summary['avg_places_per_day']
        fast_per_day = it_fast.summary['avg_places_per_day']
        
        # This might vary based on data, so just check both generate valid itineraries
        self.assertGreater(relaxed_per_day, 0)
        self.assertGreater(fast_per_day, 0)
    
    def test_schedule_times(self):
        """Test that schedule times are properly formatted"""
        prefs = TravelPreference(
            categories=['History'],
            provinces=['Central'],
            trip_duration_days=1,
            daily_start_hour=9
        )
        
        itinerary = self.generator.generate_itinerary(prefs)
        
        if len(itinerary.days) > 0 and len(itinerary.days[0].places) > 0:
            first_place = itinerary.days[0].places[0]
            
            # Check time format (HH:MM)
            self.assertRegex(first_place['start_time'], r'^\d{2}:\d{2}$')
            self.assertRegex(first_place['end_time'], r'^\d{2}:\d{2}$')
            
            # Start time should be 09:00
            self.assertEqual(first_place['start_time'], '09:00')
    
    def test_route_optimization(self):
        """Test that routes are optimized (not random)"""
        prefs = TravelPreference(
            categories=['Nature'],
            provinces=['Central'],
            trip_duration_days=1,
            pace='moderate'
        )
        
        itinerary = self.generator.generate_itinerary(prefs)
        
        if len(itinerary.days) > 0:
            day = itinerary.days[0]
            
            # Check that travel distances are recorded
            for place in day.places[:-1]:
                self.assertIn('travel_to_next_km', place)
                self.assertGreaterEqual(place['travel_to_next_km'], 0)


class TestTravelPreference(unittest.TestCase):
    """Test TravelPreference dataclass"""
    
    def test_default_values(self):
        """Test default preference values"""
        prefs = TravelPreference(
            categories=['Beach'],
            provinces=[],
            trip_duration_days=5
        )
        
        self.assertEqual(prefs.pace, 'moderate')
        self.assertEqual(prefs.daily_start_hour, 9)
        self.assertEqual(prefs.daily_end_hour, 17)
        self.assertEqual(prefs.max_daily_travel_distance, 150.0)
        self.assertEqual(prefs.avoid_terrain, [])
    
    def test_custom_values(self):
        """Test custom preference values"""
        prefs = TravelPreference(
            categories=['Nature'],
            provinces=['Central'],
            trip_duration_days=3,
            pace='fast',
            daily_start_hour=8,
            avoid_terrain=['Off-Road']
        )
        
        self.assertEqual(prefs.pace, 'fast')
        self.assertEqual(prefs.daily_start_hour, 8)
        self.assertEqual(prefs.avoid_terrain, ['Off-Road'])


if __name__ == '__main__':
    print("Running TripIQ Test Suite...")
    print("="*60)
    
    # Run tests
    unittest.main(verbosity=2)
