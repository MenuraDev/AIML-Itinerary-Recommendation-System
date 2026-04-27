"""
TripIQ Data Preprocessing Module
Phase 1: Data Loading, Cleaning, and Feature Engineering
"""

import pandas as pd
import numpy as np
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.cluster import KMeans
import pickle
import os
from typing import Tuple, Dict, List


class DataPreprocessor:
    """Handles all data preprocessing tasks for TripIQ"""
    
    def __init__(self, data_path: str = 'data/combined_with_real_distances.csv'):
        self.data_path = data_path
        self.df = None
        self.scalers = {}
        self.encoders = {}
        
    def load_data(self) -> pd.DataFrame:
        """Load and display basic info about the dataset"""
        print(f"Loading data from {self.data_path}...")
        self.df = pd.read_csv(self.data_path)
        
        print(f"\nDataset Shape: {self.df.shape}")
        print(f"\nColumns: {list(self.df.columns)}")
        print(f"\nData Types:\n{self.df.dtypes}")
        print(f"\nMissing Values:\n{self.df.isnull().sum()}")
        print(f"\nBasic Statistics:\n{self.df.describe()}")
        
        return self.df
    
    def clean_data(self) -> pd.DataFrame:
        """Handle missing values and data cleaning"""
        print("\nCleaning data...")
        
        # Check for duplicates
        duplicates = self.df.duplicated().sum()
        print(f"Duplicate rows found: {duplicates}")
        if duplicates > 0:
            self.df = self.df.drop_duplicates()
            
        # Handle missing values
        for col in self.df.columns:
            if self.df[col].isnull().any():
                if self.df[col].dtype in ['float64', 'int64']:
                    median_val = self.df[col].median()
                    self.df[col].fillna(median_val, inplace=True)
                    print(f"Filled missing {col} with median: {median_val}")
                else:
                    mode_val = self.df[col].mode()[0]
                    self.df[col].fillna(mode_val, inplace=True)
                    print(f"Filled missing {col} with mode: {mode_val}")
                    
        return self.df
    
    def engineer_features(self) -> pd.DataFrame:
        """Create new features for better modeling"""
        print("\nEngineering features...")
        
        # 1. Visit Priority Score (combination of rating and popularity proxy)
        self.df['priority_score'] = (
            self.df['Rating'] * 0.6 + 
            (10 - self.df['real_distance_from_start'] / 50) * 0.2 +
            self.df['Time_Needed (H)'] * 0.2
        ).clip(0, 10)
        
        # 2. Accessibility Score (based on terrain)
        terrain_accessibility = {
            'Paved': 1.0,
            'Hilly': 0.7,
            'Off-Road': 0.4,
            'Beach': 0.9,
            'Water': 0.5
        }
        self.df['accessibility_score'] = self.df['Terrain_Type'].map(
            lambda x: terrain_accessibility.get(x, 0.5)
        )
        
        # 3. Time Efficiency Score (rating per hour)
        self.df['time_efficiency'] = self.df['Rating'] / self.df['Time_Needed (H)'].clip(0.5, 10)
        
        # 4. Distance Category (for clustering)
        self.df['distance_category'] = pd.cut(
            self.df['real_distance_from_start'],
            bins=[0, 50, 100, 150, 200, 300, float('inf')],
            labels=['Very Near', 'Near', 'Medium', 'Far', 'Very Far', 'Extreme']
        )
        
        # 5. Category Encoding
        self.encoders['category'] = LabelEncoder()
        self.df['category_encoded'] = self.encoders['category'].fit_transform(self.df['Category'])
        
        # 6. Terrain Encoding
        self.encoders['terrain'] = LabelEncoder()
        self.df['terrain_encoded'] = self.encoders['terrain'].fit_transform(self.df['Terrain_Type'])
        
        # 7. Province Encoding
        self.encoders['province'] = LabelEncoder()
        self.df['province_encoded'] = self.encoders['province'].fit_transform(self.df['Province'])
        
        print(f"Created features: priority_score, accessibility_score, time_efficiency, distance_category")
        print(f"Encoded: category, terrain, province")
        
        return self.df
    
    def create_distance_matrix(self) -> np.ndarray:
        """Calculate Haversine distance matrix between all locations"""
        print("\nCreating distance matrix...")
        
        def haversine(lat1, lon1, lat2, lon2):
            """Calculate great-circle distance between two points"""
            R = 6371  # Earth's radius in kilometers
            
            lat1_rad = np.radians(lat1)
            lat2_rad = np.radians(lat2)
            delta_lat = np.radians(lat2 - lat1)
            delta_lon = np.radians(lon2 - lon1)
            
            a = np.sin(delta_lat/2)**2 + np.cos(lat1_rad) * np.cos(lat2_rad) * np.sin(delta_lon/2)**2
            c = 2 * np.arctan2(np.sqrt(a), np.sqrt(1-a))
            
            return R * c
        
        n_locations = len(self.df)
        distance_matrix = np.zeros((n_locations, n_locations))
        
        coords = self.df[['Latitude', 'Longitude']].values
        
        print(f"Calculating distances for {n_locations} locations...")
        for i in range(n_locations):
            if i % 100 == 0:
                print(f"Processing row {i}/{n_locations}")
            for j in range(i+1, n_locations):
                dist = haversine(coords[i, 0], coords[i, 1], coords[j, 0], coords[j, 1])
                distance_matrix[i, j] = dist
                distance_matrix[j, i] = dist
                
        print(f"Distance matrix shape: {distance_matrix.shape}")
        print(f"Distance matrix stats - Min: {distance_matrix.min():.2f}km, Max: {distance_matrix.max():.2f}km, Mean: {distance_matrix.mean():.2f}km")
        
        return distance_matrix
    
    def optimize_clusters(self, n_clusters: int = 18) -> Tuple[np.ndarray, KMeans]:
        """Re-cluster locations based on geographic proximity and features"""
        print(f"\nOptimizing clusters (k={n_clusters})...")
        
        # Features for clustering: location + normalized attributes
        cluster_features = self.df[[
            'Latitude', 'Longitude', 
            'category_encoded', 'terrain_encoded', 'province_encoded',
            'priority_score', 'accessibility_score'
        ]].values
        
        # Scale features
        scaler = StandardScaler()
        cluster_features_scaled = scaler.fit_transform(cluster_features)
        self.scalers['cluster_features'] = scaler
        
        # Apply K-Means clustering
        kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10, max_iter=300)
        self.df['optimized_cluster'] = kmeans.fit_predict(cluster_features_scaled)
        
        # Analyze clusters
        cluster_stats = self.df.groupby('optimized_cluster').agg({
            'Place_Name': 'count',
            'Rating': 'mean',
            'real_distance_from_start': 'mean',
            'Category': lambda x: x.mode()[0],
            'Province': lambda x: x.mode()[0]
        }).rename(columns={'Place_Name': 'size', 'Rating': 'avg_rating', 
                          'real_distance_from_start': 'avg_distance',
                          'Category': 'dominant_category', 'Province': 'dominant_province'})
        
        print(f"\nCluster Statistics:\n{cluster_stats}")
        
        return self.df['optimized_cluster'].values, kmeans
    
    def save_processed_data(self, output_dir: str = 'processed'):
        """Save all processed data and models"""
        print(f"\nSaving processed data to {output_dir}/...")
        
        os.makedirs(output_dir, exist_ok=True)
        
        # Save cleaned DataFrame
        self.df.to_csv(f'{output_dir}/processed_locations.csv', index=False)
        print(f"✓ Saved processed_locations.csv ({len(self.df)} locations)")
        
        # Create and save distance matrix
        distance_matrix = self.create_distance_matrix()
        np.save(f'{output_dir}/distance_matrix.npy', distance_matrix)
        print(f"✓ Saved distance_matrix.npy ({distance_matrix.shape})")
        
        # Save scalers and encoders
        with open(f'{output_dir}/preprocessors.pkl', 'wb') as f:
            pickle.dump({
                'scalers': self.scalers,
                'encoders': self.encoders
            }, f)
        print(f"✓ Saved preprocessors.pkl")
        
        # Save cluster model if exists
        if hasattr(self, 'cluster_model'):
            with open(f'{output_dir}/cluster_model.pkl', 'wb') as f:
                pickle.dump(self.cluster_model, f)
            print(f"✓ Saved cluster_model.pkl")
        
        # Create summary report
        summary = {
            'total_locations': len(self.df),
            'features': list(self.df.columns),
            'categories': self.df['Category'].unique().tolist(),
            'provinces': self.df['Province'].unique().tolist(),
            'terrain_types': self.df['Terrain_Type'].unique().tolist(),
            'distance_range': [float(self.df['real_distance_from_start'].min()), 
                              float(self.df['real_distance_from_start'].max())],
            'rating_range': [float(self.df['Rating'].min()), float(self.df['Rating'].max())]
        }
        
        with open(f'{output_dir}/data_summary.json', 'w') as f:
            import json
            json.dump(summary, f, indent=2)
        print(f"✓ Saved data_summary.json")
        
        print(f"\n✅ All data saved successfully to {output_dir}/")
        
        return output_dir
    
    def run_full_pipeline(self, n_clusters: int = 18) -> Dict:
        """Execute complete preprocessing pipeline"""
        print("="*60)
        print("TripIQ Data Preprocessing Pipeline")
        print("="*60)
        
        # Step 1: Load data
        self.load_data()
        
        # Step 2: Clean data
        self.clean_data()
        
        # Step 3: Feature engineering
        self.engineer_features()
        
        # Step 4: Optimize clusters
        cluster_labels, self.cluster_model = self.optimize_clusters(n_clusters)
        
        # Step 5: Save everything
        self.save_processed_data()
        
        print("\n" + "="*60)
        print("Pipeline Complete!")
        print("="*60)
        
        return {
            'df': self.df,
            'distance_matrix': np.load('processed/distance_matrix.npy'),
            'cluster_model': self.cluster_model,
            'preprocessors': {'scalers': self.scalers, 'encoders': self.encoders}
        }


if __name__ == "__main__":
    # Run the preprocessing pipeline
    preprocessor = DataPreprocessor(data_path='data/combined_with_real_distances.csv')
    results = preprocessor.run_full_pipeline(n_clusters=18)
    
    print("\n📊 Final Dataset Preview:")
    print(results['df'][['Place_Name', 'Category', 'Province', 'optimized_cluster', 
                         'priority_score', 'accessibility_score']].head(10))
