# Brand Normalization Design

## Overview

This design implements a brand normalization system to ensure consistent brand names across the application. The solution includes a centralized brand mapper, database migration script, and scraper integration.

## Architecture

```
┌─────────────────┐
│   Scrapers      │
│  (dubizzle,     │
│   opensooq)     │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Brand Mapper    │
│ (normalize)     │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Brand Model    │
│  (get_or_create)│
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   Database      │
└─────────────────┘
```

## Components and Interfaces

### 1. Brand Mapper Utility (`apps/common/utils/brand_mapper.py`)

**Purpose:** Centralized brand name normalization

**Interface:**
```python
class BrandMapper:
    # Canonical brand names mapping
    BRAND_MAPPING = {
        'mercedes': 'mercedes-benz',
        'mercedes benz': 'mercedes-benz',
        'mercedes-benz': 'mercedes-benz',
        'bmw': 'bmw',
        'land rover': 'land-rover',
        'landrover': 'land-rover',
        # ... more mappings
    }
    
    @staticmethod
    def normalize(brand_name: str) -> str:
        """
        Normalize brand name to canonical form.
        
        Args:
            brand_name: Raw brand name from scraper
            
        Returns:
            Canonical brand name
        """
        pass
    
    @staticmethod
    def get_canonical_name(brand_name: str) -> str:
        """
        Get canonical name for a brand variation.
        
        Args:
            brand_name: Any brand name variation
            
        Returns:
            Canonical brand name from mapping or normalized form
        """
        pass
```

### 2. Database Migration Script (`merge_brand_duplicates.py`)

**Purpose:** One-time migration to unify existing brand duplicates

**Process:**
1. Identify brand groups (variations of same brand)
2. Select canonical brand (most cars or from mapping)
3. Update all cars to use canonical brand
4. Delete duplicate brands
5. Log all operations

**Safety Features:**
- Transaction-based (rollback on error)
- Dry-run mode for testing
- Detailed logging
- Backup recommendation

### 3. Scraper Integration

**Modified Components:**
- `apps/scrapers/services/base_scraper.py`
- `apps/scrapers/services/dubizzle_scraper.py`
- `apps/scrapers/services/opensooq_scraper.py`

**Changes:**
```python
from apps.common.utils.brand_mapper import BrandMapper

# Before saving car
raw_brand_name = extracted_data['brand']
canonical_brand_name = BrandMapper.normalize(raw_brand_name)

# Use canonical name for get_or_create
brand, created = Brand.objects.get_or_create(
    name=canonical_brand_name
)
```

## Data Models

### Brand Model (Existing)
```python
class Brand(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(unique=True)
    logo = models.URLField(blank=True, null=True)
    
    # No changes needed to model
```

### Brand Mapping Dictionary
```python
BRAND_MAPPING = {
    # Mercedes variations
    'mercedes': 'mercedes-benz',
    'mercedes benz': 'mercedes-benz',
    'mercedes-benz': 'mercedes-benz',
    
    # BMW variations
    'bmw': 'bmw',
    
    # Land Rover variations
    'land rover': 'land-rover',
    'landrover': 'land-rover',
    'land-rover': 'land-rover',
    
    # Range Rover variations
    'range rover': 'land-rover',  # Range Rover is a Land Rover model
    'rangerover': 'land-rover',
    
    # Jaguar Land Rover
    'jaguar': 'jaguar',
    
    # Add more as needed
}
```

## Error Handling

### Brand Mapper
- **Invalid input:** Return normalized form if no mapping exists
- **Empty string:** Return empty string
- **None value:** Raise ValueError

### Migration Script
- **Database error:** Rollback transaction, log error
- **Duplicate canonical names:** Skip, log warning
- **Foreign key constraints:** Handle with proper ordering

### Scraper Integration
- **Normalization failure:** Log warning, use original name
- **Brand creation failure:** Log error, skip car

## Testing Strategy

### Unit Tests
1. **BrandMapper.normalize()**
   - Test known variations → canonical names
   - Test unknown brands → normalized form
   - Test edge cases (empty, None, special chars)

2. **BrandMapper.get_canonical_name()**
   - Test mapping lookup
   - Test fallback to normalization

### Integration Tests
1. **Migration Script**
   - Test with sample duplicate brands
   - Verify car reassignment
   - Verify duplicate deletion
   - Test rollback on error

2. **Scraper Integration**
   - Test brand normalization in scraping flow
   - Verify no duplicates created
   - Test with various brand name formats

### Manual Testing
1. Run migration on staging database
2. Verify brand counts before/after
3. Check API responses for consistency
4. Test scraper with new data

## Implementation Notes

### Phase 1: Create Brand Mapper
- Create utility module
- Add comprehensive brand mapping
- Write unit tests

### Phase 2: Database Migration
- Create migration script with dry-run
- Test on copy of production data
- Run migration with logging
- Verify results

### Phase 3: Scraper Integration
- Update base scraper
- Update specific scrapers
- Test with sample scrapes
- Deploy and monitor

### Phase 4: Validation
- Check API responses
- Verify frontend display
- Monitor for new duplicates
- Update mapping as needed
