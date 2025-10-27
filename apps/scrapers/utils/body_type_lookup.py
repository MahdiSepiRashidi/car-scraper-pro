"""
Body Type Lookup Utility

This module provides functionality to look up body types from the car dictionary
based on brand and model names. This replaces scraping body types from websites.
"""

import json
from pathlib import Path
from typing import Optional, Dict, Tuple
from functools import lru_cache


class BodyTypeLookup:
    """
    Lookup body types from car dictionary based on brand and model.
    
    This class loads the car-dictionary.json file and provides efficient
    lookup of body types without scraping from websites.
    """
    
    _instance = None
    _mapping: Dict[Tuple[str, str], str] = {}
    
    def __new__(cls):
        """Singleton pattern to ensure only one instance loads the dictionary."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load_dictionary()
        return cls._instance
    
    def _load_dictionary(self):
        """Load and parse the car dictionary JSON file."""
        # Find the dictionary file (should be in project root)
        current_dir = Path(__file__).resolve()
        project_root = current_dir.parent.parent.parent.parent
        dict_path = project_root / 'car-dictionary.json'
        
        if not dict_path.exists():
            raise FileNotFoundError(
                f"Car dictionary not found at {dict_path}. "
                "Please ensure car-dictionary.json exists in the project root."
            )
        
        with open(dict_path, 'r', encoding='utf-8') as f:
            dictionary = json.load(f)
        
        # Build the mapping
        self._mapping = self._build_mapping(dictionary)
    
    @staticmethod
    def _normalize_name(name: str) -> str:
        """Normalize brand/model names for consistent matching."""
        if not name:
            return ""
        return name.lower().strip().replace('-', ' ').replace('_', ' ')
    
    def _build_mapping(self, dictionary: list) -> Dict[Tuple[str, str], str]:
        """Build a mapping of (brand, model) -> body_type from dictionary."""
        mapping = {}
        
        for brand_entry in dictionary:
            brand_name = self._normalize_name(brand_entry.get('car_make', ''))
            
            for model_entry in brand_entry.get('models', []):
                model_name = self._normalize_name(model_entry.get('model', ''))
                body_type = model_entry.get('body_type', '').lower().strip()
                
                if brand_name and model_name and body_type:
                    key = (brand_name, model_name)
                    mapping[key] = body_type
        
        return mapping
    
    def get_body_type(self, brand: str, model: str) -> Optional[str]:
        """
        Get body type for a given brand and model.
        
        Args:
            brand: Car brand/make name
            model: Car model name
            
        Returns:
            Body type string if found in dictionary, None otherwise
            
        Example:
            >>> lookup = BodyTypeLookup()
            >>> lookup.get_body_type('Toyota', 'Camry')
            'sedan'
            >>> lookup.get_body_type('Toyota', '4 Runner')
            'suv'
        """
        brand_norm = self._normalize_name(brand)
        model_norm = self._normalize_name(model)
        key = (brand_norm, model_norm)
        
        return self._mapping.get(key)
    
    def has_body_type(self, brand: str, model: str) -> bool:
        """
        Check if body type exists in dictionary for given brand and model.
        
        Args:
            brand: Car brand/make name
            model: Car model name
            
        Returns:
            True if body type is found, False otherwise
        """
        return self.get_body_type(brand, model) is not None
    
    def get_stats(self) -> Dict[str, int]:
        """
        Get statistics about the loaded dictionary.
        
        Returns:
            Dictionary with statistics about loaded data
        """
        body_types = set(self._mapping.values())
        
        return {
            'total_combinations': len(self._mapping),
            'unique_body_types': len(body_types),
            'body_types': sorted(body_types)
        }


# Convenience function for quick lookups
@lru_cache(maxsize=1)
def get_lookup_instance() -> BodyTypeLookup:
    """Get the singleton BodyTypeLookup instance (cached)."""
    return BodyTypeLookup()


def lookup_body_type(brand: str, model: str) -> Optional[str]:
    """
    Convenience function to look up body type.
    
    Args:
        brand: Car brand/make name
        model: Car model name
        
    Returns:
        Body type string if found, None otherwise
        
    Example:
        >>> from apps.scrapers.utils.body_type_lookup import lookup_body_type
        >>> lookup_body_type('Toyota', 'Camry')
        'sedan'
    """
    lookup = get_lookup_instance()
    return lookup.get_body_type(brand, model)
