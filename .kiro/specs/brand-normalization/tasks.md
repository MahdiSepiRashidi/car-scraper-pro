# Implementation Plan

- [x] 1. Create Brand Mapper Utility
  - Create `apps/common/utils/brand_mapper.py` with BrandMapper class
  - Implement `normalize()` method for basic normalization (lowercase, hyphenate)
  - Implement `get_canonical_name()` method with mapping lookup
  - Add comprehensive BRAND_MAPPING dictionary with common variations
  - _Requirements: 1.3, 1.4, 4.1, 4.2, 4.3, 4.4, 4.5_

- [ ]* 1.1 Write unit tests for BrandMapper
  - Test normalize() with various inputs (spaces, hyphens, case variations)
  - Test get_canonical_name() with mapped and unmapped brands
  - Test edge cases (empty string, None, special characters)
  - _Requirements: 1.3, 1.4_

- [x] 2. Create Database Migration Script
  - Create `merge_brand_duplicates.py` management command
  - Implement brand grouping logic (identify variations)
  - Implement safe merge logic with transaction support
  - Add dry-run mode for testing
  - Add detailed logging for all operations
  - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5_

- [x] 2.1 Add safety features to migration script
  - Implement transaction rollback on error
  - Add car count verification before/after merge
  - Add backup recommendation message
  - Implement duplicate brand deletion only after successful car reassignment
  - _Requirements: 2.3, 2.4, 2.5_

- [ ]* 2.2 Test migration script on sample data
  - Create test database with sample duplicates
  - Run dry-run mode and verify output
  - Run actual migration and verify results
  - Test rollback on simulated error
  - _Requirements: 2.1, 2.2, 2.3_

- [x] 3. Integrate Brand Mapper into Base Scraper
  - Import BrandMapper in `apps/scrapers/services/base_scraper.py`
  - Add brand normalization before Brand.objects.get_or_create()
  - Update _get_or_create_brand() method to use canonical names
  - Add logging for brand normalization
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5_

- [ ] 4. Update Dubizzle Scraper
  - Verify brand extraction uses base scraper's _get_or_create_brand()
  - Test with sample Dubizzle data
  - Verify no duplicate brands created
  - _Requirements: 3.1, 3.2, 3.4, 3.5_

- [ ] 5. Update OpenSooq Scraper
  - Verify brand extraction uses base scraper's _get_or_create_brand()
  - Test with sample OpenSooq data
  - Verify no duplicate brands created
  - _Requirements: 3.1, 3.2, 3.4, 3.5_

- [ ] 6. Run Database Migration
  - Backup current database
  - Run migration script in dry-run mode
  - Review dry-run output
  - Run actual migration
  - Verify brand counts and car assignments
  - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5_

- [ ] 7. Verify API Consistency
  - Test `/api/landing/wizard/makes` endpoint
  - Verify only canonical brand names returned
  - Test car listing endpoints for brand name consistency
  - Check frontend display for duplicate brands
  - _Requirements: 1.1, 5.1, 5.2, 5.3_

- [ ]* 7.1 Integration testing
  - Test full scraping flow with brand normalization
  - Verify new scraped cars use canonical brands
  - Monitor for any new duplicate brand creation
  - Test API responses after migration
  - _Requirements: 3.1, 3.2, 3.5, 5.1, 5.2_
