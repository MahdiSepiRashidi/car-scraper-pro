"""
Duplicate detection service for car listings.

This module provides sophisticated duplicate detection capabilities for car
listings across different platforms. It uses multiple algorithms and heuristics
to identify potential duplicates based on various car attributes.

Classes:
    DuplicateDetector: Main class for detecting duplicate car listings
    SimilarityCalculator: Calculates similarity scores between car records
    DuplicateAnalyzer: Analyzes and categorizes detected duplicates
"""

import logging
import re
from typing import Dict, List, Tuple, Optional, Set
from decimal import Decimal
from difflib import SequenceMatcher
from collections import defaultdict

from django.db.models import Q, F, Count
from django.utils import timezone

from apps.common.utils import clean_text, normalize_brand_name
from ..models import Car, Brand, CarModel

logger = logging.getLogger(__name__)


class DuplicateDetector:
    """
    Main duplicate detection service for car listings.

    This class implements multiple strategies for detecting duplicate car
    listings, including exact matches, fuzzy matching, and similarity scoring.
    It can detect duplicates within the same platform or across platforms.

    Detection strategies:
    - External ID matching (same platform)
    - Title similarity analysis
    - Brand/Model/Year/Price matching
    - Phone number matching
    - Image similarity (basic URL matching)
    - Seller information matching
    """

    def __init__(self):
        """Initialize the duplicate detector."""
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        self.similarity_calculator = SimilarityCalculator()
        self.duplicate_analyzer = DuplicateAnalyzer()

        # Thresholds for duplicate detection
        self.similarity_thresholds = {
            'title_similarity': 0.85,
            'overall_similarity': 0.80,
            'phone_match': 1.0,
            'exact_match': 1.0,
            'price_tolerance': 0.05  # 5% price difference tolerance
        }

    def find_duplicates_for_car(self, car: Car, include_same_platform: bool = True) -> List[Tuple[Car, float]]:
        """
        Find potential duplicates for a specific car.

        Args:
            car (Car): Car to find duplicates for
            include_same_platform (bool): Whether to include cars from same platform

        Returns:
            List[Tuple[Car, float]]: List of (duplicate_car, similarity_score) tuples
        """
        self.logger.debug(f"Finding duplicates for car {car.id}: {car}")

        # Build base queryset for potential duplicates
        base_queryset = Car.objects.filter(is_available=True).exclude(id=car.id)

        if not include_same_platform:
            base_queryset = base_queryset.exclude(platform=car.platform)

        # Strategy 1: Exact external ID match (same platform only)
        exact_matches = []
        if include_same_platform:
            exact_matches = list(base_queryset.filter(
                platform=car.platform,
                external_id=car.external_id
            ))

        # Strategy 2: Phone number matching
        phone_matches = []
        if car.phone_number:
            cleaned_phone = self._clean_phone_number(car.phone_number)
            if cleaned_phone:
                phone_matches = list(base_queryset.filter(
                    phone_number__icontains=cleaned_phone[-8:]  # Last 8 digits
                ))

        # Strategy 3: Brand/Model/Year matching with price similarity
        brand_model_matches = list(base_queryset.filter(
            brand=car.brand,
            model=car.model,
            year=car.year
        ))

        # Filter by price similarity if car has price
        if car.price and brand_model_matches:
            price_tolerance = car.price * Decimal(str(self.similarity_thresholds['price_tolerance']))
            brand_model_matches = [
                c for c in brand_model_matches
                if c.price and abs(c.price - car.price) <= price_tolerance
            ]

        # Strategy 4: Title similarity matching
        title_matches = []
        if car.title:
            # Get cars with similar titles
            potential_title_matches = base_queryset.filter(
                brand=car.brand  # At least same brand
            )[:500]  # Limit for performance

            for potential_match in potential_title_matches:
                if potential_match.title:
                    similarity = self.similarity_calculator.calculate_title_similarity(
                        car.title, potential_match.title
                    )
                    if similarity >= self.similarity_thresholds['title_similarity']:
                        title_matches.append(potential_match)

        # Combine all potential matches and calculate similarity scores
        all_potential_matches = set(exact_matches + phone_matches + brand_model_matches + title_matches)

        duplicates = []
        for potential_duplicate in all_potential_matches:
            similarity_score = self.similarity_calculator.calculate_overall_similarity(
                car, potential_duplicate
            )

            # Apply different thresholds based on match type
            threshold = self.similarity_thresholds['overall_similarity']

            if potential_duplicate in exact_matches:
                threshold = self.similarity_thresholds['exact_match']
            elif potential_duplicate in phone_matches:
                threshold = self.similarity_thresholds['phone_match']

            if similarity_score >= threshold:
                duplicates.append((potential_duplicate, similarity_score))

        # Sort by similarity score (highest first)
        duplicates.sort(key=lambda x: x[1], reverse=True)

        self.logger.debug(f"Found {len(duplicates)} potential duplicates for car {car.id}")
        return duplicates

    def find_all_duplicates(self, batch_size: int = 100) -> Dict[str, List[Tuple[Car, List[Car]]]]:
        """
        Find all duplicate groups in the database.

        Args:
            batch_size (int): Number of cars to process at once

        Returns:
            Dict[str, List[Tuple[Car, List[Car]]]]: Duplicate groups categorized by type
        """
        self.logger.info("Starting comprehensive duplicate detection")

        duplicate_groups = {
            'exact_duplicates': [],
            'cross_platform_duplicates': [],
            'similar_listings': [],
            'phone_duplicates': []
        }

        # Get all active cars ordered by creation date (newest first)
        all_cars = Car.objects.filter(is_available=True).order_by('-created_at')
        total_cars = all_cars.count()

        processed_cars = set()

        for i in range(0, total_cars, batch_size):
            batch = all_cars[i:i + batch_size]

            for car in batch:
                if car.id in processed_cars:
                    continue

                # Find duplicates for this car
                duplicates = self.find_duplicates_for_car(car)

                if duplicates:
                    # Categorize the duplicates
                    duplicate_cars = [dup[0] for dup in duplicates]

                    # Determine the type of duplicate group
                    group_type = self._categorize_duplicate_group(car, duplicates)

                    duplicate_groups[group_type].append((car, duplicate_cars))

                    # Mark all cars in this group as processed
                    processed_cars.add(car.id)
                    for dup_car, _ in duplicates:
                        processed_cars.add(dup_car.id)

            # Log progress
            processed_so_far = min(i + batch_size, total_cars)
            self.logger.info(f"Processed {processed_so_far}/{total_cars} cars for duplicate detection")

        # Log summary
        total_groups = sum(len(groups) for groups in duplicate_groups.values())
        self.logger.info(f"Found {total_groups} duplicate groups")

        for group_type, groups in duplicate_groups.items():
            if groups:
                self.logger.info(f"  {group_type}: {len(groups)} groups")

        return duplicate_groups

    def mark_duplicates(self, primary_car: Car, duplicate_cars: List[Car],
                        action: str = 'deactivate') -> Dict[str, int]:
        """
        Mark cars as duplicates and take specified action.

        Args:
            primary_car (Car): The car to keep as primary
            duplicate_cars (List[Car]): Cars to mark as duplicates
            action (str): Action to take ('deactivate', 'merge', 'flag')

        Returns:
            Dict[str, int]: Statistics about the operation
        """
        stats = {'processed': 0, 'deactivated': 0, 'flagged': 0, 'errors': 0}

        for duplicate_car in duplicate_cars:
            try:
                if action == 'deactivate':
                    duplicate_car.is_active = False
                    duplicate_car.processing_notes = f"Marked as duplicate of car {primary_car.id}"
                    duplicate_car.save(update_fields=['is_active', 'processing_notes'])
                    stats['deactivated'] += 1

                elif action == 'flag':
                    duplicate_car.processing_notes = f"Flagged as potential duplicate of car {primary_car.id}"
                    duplicate_car.save(update_fields=['processing_notes'])
                    stats['flagged'] += 1

                stats['processed'] += 1

            except Exception as e:
                self.logger.error(f"Error processing duplicate car {duplicate_car.id}: {e}")
                stats['errors'] += 1

        return stats

    def _categorize_duplicate_group(self, primary_car: Car, duplicates: List[Tuple[Car, float]]) -> str:
        """Categorize the type of duplicate group."""
        duplicate_cars = [dup[0] for dup in duplicates]

        # Check if all duplicates are from same platform
        platforms = {primary_car.platform.name}
        platforms.update(car.platform.name for car in duplicate_cars)

        if len(platforms) == 1:
            # Same platform duplicates
            # Check if they have same external ID
            external_ids = {primary_car.external_id}
            external_ids.update(car.external_id for car in duplicate_cars)

            if len(external_ids) == 1:
                return 'exact_duplicates'
            else:
                return 'similar_listings'
        else:
            # Cross-platform duplicates
            return 'cross_platform_duplicates'

    def _clean_phone_number(self, phone: str) -> Optional[str]:
        """Clean phone number for comparison."""
        if not phone:
            return None

        # Remove all non-digit characters
        cleaned = re.sub(r'[^\d]', '', phone)

        # Return last 8 digits if we have enough
        if len(cleaned) >= 8:
            return cleaned[-8:]

        return cleaned if len(cleaned) >= 6 else None


class SimilarityCalculator:
    """Calculates similarity scores between car records."""

    def __init__(self):
        """Initialize similarity calculator."""
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")

    def calculate_overall_similarity(self, car1: Car, car2: Car) -> float:
        """
        Calculate overall similarity score between two cars.

        Args:
            car1 (Car): First car to compare
            car2 (Car): Second car to compare

        Returns:
            float: Similarity score between 0.0 and 1.0
        """
        similarity_scores = {}
        weights = {}

        # Title similarity (high weight)
        if car1.title and car2.title:
            similarity_scores['title'] = self.calculate_title_similarity(car1.title, car2.title)
            weights['title'] = 0.25

        # Brand/Model/Year exact match (high weight)
        brand_model_year_score = 0.0
        if car1.brand_id == car2.brand_id:
            brand_model_year_score += 0.4
        if car1.model_id == car2.model_id:
            brand_model_year_score += 0.4
        if car1.year == car2.year:
            brand_model_year_score += 0.2

        similarity_scores['brand_model_year'] = brand_model_year_score
        weights['brand_model_year'] = 0.30

        # Price similarity (medium weight)
        if car1.price and car2.price:
            price_diff = abs(car1.price - car2.price)
            max_price = max(car1.price, car2.price)
            price_similarity = 1.0 - (price_diff / max_price)
            similarity_scores['price'] = max(0.0, price_similarity)
            weights['price'] = 0.20

        # Mileage similarity (medium weight)
        if car1.mileage and car2.mileage:
            mileage_diff = abs(car1.mileage - car2.mileage)
            max_mileage = max(car1.mileage, car2.mileage)
            if max_mileage > 0:
                mileage_similarity = 1.0 - (mileage_diff / max_mileage)
                similarity_scores['mileage'] = max(0.0, mileage_similarity)
                weights['mileage'] = 0.10

        # Phone number exact match (medium weight)
        if car1.phone_number and car2.phone_number:
            phone1 = self._clean_phone_for_comparison(car1.phone_number)
            phone2 = self._clean_phone_for_comparison(car2.phone_number)
            if phone1 and phone2:
                phone_similarity = 1.0 if phone1 == phone2 else 0.0
                similarity_scores['phone'] = phone_similarity
                weights['phone'] = 0.15

        # Calculate weighted average
        if not similarity_scores:
            return 0.0

        total_weight = sum(weights[key] for key in similarity_scores.keys())
        if total_weight == 0:
            return 0.0

        weighted_sum = sum(
            similarity_scores[key] * weights[key]
            for key in similarity_scores.keys()
        )

        overall_similarity = weighted_sum / total_weight

        return round(overall_similarity, 3)

    def calculate_title_similarity(self, title1: str, title2: str) -> float:
        """
        Calculate similarity between two car titles.

        Args:
            title1 (str): First title
            title2 (str): Second title

        Returns:
            float: Similarity score between 0.0 and 1.0
        """
        if not title1 or not title2:
            return 0.0

        # Clean and normalize titles
        clean_title1 = self._normalize_title(title1)
        clean_title2 = self._normalize_title(title2)

        if not clean_title1 or not clean_title2:
            return 0.0

        # Use sequence matcher for basic similarity
        basic_similarity = SequenceMatcher(None, clean_title1, clean_title2).ratio()

        # Extract key components for more sophisticated matching
        components1 = self._extract_title_components(clean_title1)
        components2 = self._extract_title_components(clean_title2)

        # Calculate component-wise similarity
        component_similarity = self._calculate_component_similarity(components1, components2)

        # Combine basic and component similarities
        combined_similarity = (basic_similarity * 0.4) + (component_similarity * 0.6)

        return round(combined_similarity, 3)

    def _normalize_title(self, title: str) -> str:
        """Normalize title for comparison."""
        if not title:
            return ""

        # Clean text and convert to lowercase
        normalized = clean_text(title).lower()

        # Remove common words that don't add value for comparison
        stop_words = {
            'for', 'sale', 'car', 'auto', 'vehicle', 'good', 'condition',
            'excellent', 'perfect', 'clean', 'gcc', 'agent', 'maintained',
            'low', 'mileage', 'km', 'kms', 'urgent', 'quick', 'price'
        }

        words = normalized.split()
        filtered_words = [word for word in words if word not in stop_words]

        return ' '.join(filtered_words)

    def _extract_title_components(self, title: str) -> Dict[str, str]:
        """Extract key components from car title."""
        components = {}

        # Extract year
        year_match = re.search(r'\b(19|20)\d{2}\b', title)
        if year_match:
            components['year'] = year_match.group()

        # Extract potential brand (first word)
        words = title.split()
        if words:
            components['potential_brand'] = words[0]

        # Extract numbers (could be engine size, model numbers, etc.)
        numbers = re.findall(r'\b\d+(?:\.\d+)?\b', title)
        components['numbers'] = set(numbers)

        return components

    def _calculate_component_similarity(self, comp1: Dict[str, str], comp2: Dict[str, str]) -> float:
        """Calculate similarity between title components."""
        similarity_scores = []

        # Year comparison
        if 'year' in comp1 and 'year' in comp2:
            year_similarity = 1.0 if comp1['year'] == comp2['year'] else 0.0
            similarity_scores.append(year_similarity)

        # Brand comparison
        if 'potential_brand' in comp1 and 'potential_brand' in comp2:
            brand1 = normalize_brand_name(comp1['potential_brand'])
            brand2 = normalize_brand_name(comp2['potential_brand'])
            brand_similarity = 1.0 if brand1 == brand2 else 0.0
            similarity_scores.append(brand_similarity)

        # Numbers comparison (Jaccard similarity)
        if 'numbers' in comp1 and 'numbers' in comp2:
            set1, set2 = comp1['numbers'], comp2['numbers']
            if set1 or set2:
                intersection = len(set1.intersection(set2))
                union = len(set1.union(set2))
                jaccard_similarity = intersection / union if union > 0 else 0.0
                similarity_scores.append(jaccard_similarity)

        return sum(similarity_scores) / len(similarity_scores) if similarity_scores else 0.0

    def _clean_phone_for_comparison(self, phone: str) -> Optional[str]:
        """Clean phone number for similarity comparison."""
        if not phone:
            return None

        # Remove all non-digit characters
        cleaned = re.sub(r'[^\d]', '', phone)

        # Return last 8 digits if available
        return cleaned[-8:] if len(cleaned) >= 8 else cleaned


class DuplicateAnalyzer:
    """Analyzes and categorizes detected duplicates."""

    def __init__(self):
        """Initialize duplicate analyzer."""
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")

    def analyze_duplicate_patterns(self, duplicate_groups: Dict[str, List[Tuple[Car, List[Car]]]]) -> Dict[str, Any]:
        """
        Analyze patterns in detected duplicates.

        Args:
            duplicate_groups: Duplicate groups from DuplicateDetector

        Returns:
            Dict[str, Any]: Analysis results and statistics
        """
        analysis = {
            'summary': {},
            'platform_analysis': defaultdict(int),
            'brand_analysis': defaultdict(int),
            'duplicate_reasons': defaultdict(int),
            'recommendations': []
        }

        total_duplicates = 0
        total_groups = 0

        for group_type, groups in duplicate_groups.items():
            group_count = len(groups)
            total_groups += group_count

            analysis['summary'][group_type] = {
                'groups': group_count,
                'total_cars': sum(len(duplicates) + 1 for _, duplicates in groups)
            }

            total_duplicates += analysis['summary'][group_type]['total_cars']

            # Analyze platforms involved
            for primary_car, duplicate_cars in groups:
                all_cars = [primary_car] + duplicate_cars
                platforms = {car.platform.name for car in all_cars}

                for platform in platforms:
                    analysis['platform_analysis'][platform] += 1

                # Analyze brands
                brands = {car.brand.name for car in all_cars}
                for brand in brands:
                    analysis['brand_analysis'][brand] += 1

        # Generate recommendations
        analysis['recommendations'] = self._generate_recommendations(analysis)

        analysis['summary']['total_groups'] = total_groups
        analysis['summary']['total_duplicates'] = total_duplicates

        return analysis

    def _generate_recommendations(self, analysis: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on duplicate analysis."""
        recommendations = []

        # Check if certain platforms have high duplicate rates
        platform_counts = analysis['platform_analysis']
        if platform_counts:
            max_platform = max(platform_counts.items(), key=lambda x: x[1])
            if max_platform[1] > 10:
                recommendations.append(
                    f"Platform '{max_platform[0]}' has high duplicate rate ({max_platform[1]} groups). "
                    "Consider improving duplicate detection during scraping."
                )

        # Check for cross-platform duplicates
        cross_platform_groups = analysis['summary'].get('cross_platform_duplicates', {}).get('groups', 0)
        if cross_platform_groups > 5:
            recommendations.append(
                f"Found {cross_platform_groups} cross-platform duplicate groups. "
                "Consider implementing cross-platform deduplication during processing."
            )

        # Check for exact duplicates
        exact_groups = analysis['summary'].get('exact_duplicates', {}).get('groups', 0)
        if exact_groups > 3:
            recommendations.append(
                f"Found {exact_groups} exact duplicate groups. "
                "Review scraping logic to prevent collecting same listing multiple times."
            )

        return recommendations


def run_duplicate_detection(include_cross_platform: bool = True,
                            batch_size: int = 100) -> Dict[str, Any]:
    """
    Run comprehensive duplicate detection and return results.

    Args:
        include_cross_platform (bool): Whether to detect cross-platform duplicates
        batch_size (int): Batch size for processing

    Returns:
        Dict[str, Any]: Detection results and analysis
    """
    detector = DuplicateDetector()
    analyzer = DuplicateAnalyzer()

    # Find all duplicates
    duplicate_groups = detector.find_all_duplicates(batch_size=batch_size)

    # Analyze the results
    analysis = analyzer.analyze_duplicate_patterns(duplicate_groups)

    return {
        'duplicate_groups': duplicate_groups,
        'analysis': analysis,
        'timestamp': timezone.now().isoformat()
    }