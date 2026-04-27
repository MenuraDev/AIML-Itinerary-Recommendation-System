# TripIQ - AI-Powered Travel Itinerary Generator

## Overview
TripIQ is an intelligent travel recommendation system that automatically generates optimized day-by-day itineraries for tourists visiting Sri Lanka. Starting from Bandaranaike Airport, it creates personalized travel plans based on user preferences.

## Project Structure
```
TripIQ/
├── data/                           # Raw data files
│   └── combined_with_real_distances.csv
├── processed/                      # Processed data (generated)
│   ├── processed_locations.csv     # Enhanced location data
│   ├── distance_matrix.npy         # 727x727 distance matrix
│   ├── cluster_model.pkl          # K-Means clustering model
│   ├── preprocessors.pkl          # Scalers and encoders
│   └── data_summary.json          # Data statistics
├── src/                            # Source code
│   ├── data_preprocessing.py      # Phase 1: Data pipeline
│   └── itinerary_generator.py     # Phase 2: Core algorithm
├── notebooks/                      # Jupyter notebooks for experimentation
├── tests/                          # Test files
├── models/                         # Saved ML models
└── requirements.txt                # Python dependencies
```

## Features

### Phase 1: Data Preprocessing ✅
- **Data Loading & Cleaning**: Handles 728 tourist locations across Sri Lanka
- **Feature Engineering**:
  - Priority score (rating + distance + time efficiency)
  - Accessibility score (terrain-based)
  - Time efficiency metric
  - Distance categories
  - Encoded categorical variables
- **Geographic Clustering**: K-Means optimization with 18 clusters
- **Distance Matrix**: Haversine formula calculation between all location pairs
- **Data Export**: Saves processed data in multiple formats

### Phase 2: Itinerary Generation ✅
- **Smart Filtering**: By category, province, terrain preferences
- **Cluster Selection**: Automatically chooses optimal clusters based on trip duration
- **Time Allocation**: Distributes attractions across days respecting time constraints
- **Route Optimization**: Nearest neighbor algorithm minimizes travel distance
- **Schedule Building**: Creates hourly schedules with:
  - Start/end times for each attraction
  - Travel time calculations between locations
  - Pace adjustments (relaxed/moderate/fast)
- **Multi-day Planning**: Supports flexible trip durations

## Installation

```bash
# Create virtual environment (optional but recommended)
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

## Usage

### Run Complete Pipeline
```bash
cd TripIQ

# Step 1: Preprocess data
python src/data_preprocessing.py

# Step 2: Generate sample itinerary
python src/itinerary_generator.py
```

### Programmatic Usage
```python
from src.itinerary_generator import ItineraryGenerator, TravelPreference

# Initialize generator
generator = ItineraryGenerator()

# Define preferences
prefs = TravelPreference(
    categories=['Beach', 'Nature', 'History'],
    provinces=['Southern', 'Central'],
    trip_duration_days=5,
    pace='moderate',  # relaxed, moderate, or fast
    daily_start_hour=9,
    avoid_terrain=['Off-Road']
)

# Generate itinerary
itinerary = generator.generate_itinerary(prefs)

# Convert to dictionary for JSON export
result = generator.itinerary_to_dict(itinerary)
```

## Data Description

### Input Data (combined_with_real_distances.csv)
- **728 locations** across Sri Lanka
- Columns: Place_ID, Place_Name, City, Province, Category, Latitude, Longitude, 
  Terrain_Type, Time_Needed (H), Rating, real_distance_from_start
- Categories: Religious, Nature, Beach, History, Museum, Adventure, Hiking, etc.
- Provinces: Central, Southern, Northern, Eastern, Western, Uva, Sabaragamuwa, etc.
- Distance range: 6.6km - 426.7km from airport

### Processed Features
- **priority_score**: Composite score (0-10) for attraction importance
- **accessibility_score**: Terrain difficulty (0.4-1.0)
- **time_efficiency**: Rating per hour spent
- **optimized_cluster**: Assigned cluster (0-17)
- **Encoded features**: category_encoded, terrain_encoded, province_encoded

## Algorithm Details

### Cluster Selection
Scores clusters based on:
- Number of attractions (40%)
- Average rating (30%)
- Priority score (30%)

Selects top `min(days * 2, available_clusters)` clusters

### Route Optimization
Uses nearest neighbor heuristic:
1. Start with highest priority attraction
2. Repeatedly visit nearest unvisited attraction
3. Calculate realistic travel times (40 km/h average)

### Daily Scheduling
- Base: 8 hours per day (adjustable by pace)
- Relaxed pace: 1.5x time per activity
- Moderate pace: 1.0x time
- Fast pace: 0.7x time
- Includes 15-minute minimum travel buffers

## Output Format

The generated itinerary includes:
```json
{
  "user_preferences": {...},
  "days": [
    {
      "day_number": 1,
      "places": [
        {
          "name": "Galle Dutch Fort",
          "start_time": "09:00",
          "end_time": "12:00",
          "duration_hours": 3.0,
          "category": "History",
          "rating": 4.8,
          "travel_to_next_km": 15.3
        }
      ],
      "total_travel_distance": 125.4,
      "total_visit_time": 6.5,
      "estimated_start_time": "09:00",
      "estimated_end_time": "17:30"
    }
  ],
  "summary": {
    "total_days": 5,
    "total_places": 45,
    "total_distance_km": 523.7,
    "avg_places_per_day": 9.0,
    "categories_covered": ["Beach", "Nature", "History"]
  }
}
```

## Next Steps (Phase 3-5)

### Phase 3: Backend API
- Flask REST API endpoints
- Request caching
- Database integration for saving itineraries

### Phase 4: Frontend
- React UI redesign
- Interactive map visualization
- Day-by-day timeline display
- Export to PDF/email

### Phase 5: Advanced Features
- Real-time traffic integration
- Weather-based adjustments
- Accommodation recommendations
- Budget estimation

## Performance

- **Preprocessing**: ~2 minutes for 727 locations
- **Itinerary Generation**: <5 seconds for 5-day trip
- **Distance Matrix**: 4.1MB (727x727)
- **Memory Usage**: ~50MB during generation

## License
MIT License

## Contributors
TripIQ Development Team
