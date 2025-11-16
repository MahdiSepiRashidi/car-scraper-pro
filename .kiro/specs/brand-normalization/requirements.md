# Requirements Document

## Introduction

Users should see consistent brand names across the application. Currently, the same brand appears with multiple variations (e.g., "mercedes", "mercedes benz", "mercedes-benz"), causing confusion and splitting car counts across duplicate entries.

## Glossary

- **Brand**: The manufacturer of a vehicle (e.g., Toyota, Mercedes-Benz, BMW)
- **Brand Normalization**: The process of converting variant brand names to a single canonical form
- **Canonical Name**: The official, standardized name for a brand
- **Scraper**: The system component that extracts car data from external sources
- **Brand Mapper**: A utility that maps brand name variations to their canonical forms

## Requirements

### Requirement 1: Brand Name Consistency

**User Story:** As a user browsing cars, I want to see each brand listed only once with its correct official name, so that I can easily find all cars from that manufacturer.

#### Acceptance Criteria

1. WHEN a user views the brand list, THE System SHALL display each brand exactly once with its canonical name
2. WHEN a user searches for a brand using any known variation, THE System SHALL return results for the canonical brand
3. THE System SHALL maintain a mapping of brand name variations to canonical names
4. THE System SHALL normalize brand names to lowercase with hyphens for comparison (e.g., "Mercedes-Benz" → "mercedes-benz")

### Requirement 2: Database Brand Unification

**User Story:** As a system administrator, I want all existing brand duplicates merged into canonical brands, so that historical data is consistent.

#### Acceptance Criteria

1. THE System SHALL identify all brand name variations in the database
2. THE System SHALL merge duplicate brands by reassigning all cars to the canonical brand
3. WHEN merging brands, THE System SHALL preserve all car data without loss
4. THE System SHALL delete duplicate brand entries after successful merge
5. THE System SHALL log all merge operations for audit purposes

### Requirement 3: Scraper Brand Normalization

**User Story:** As a system, I want to normalize brand names during scraping, so that new data uses canonical names from the start.

#### Acceptance Criteria

1. WHEN a scraper extracts a brand name, THE System SHALL normalize it before database lookup
2. THE System SHALL use the brand mapper to convert variations to canonical names
3. IF a brand name has no mapping, THE System SHALL use the normalized form (lowercase, hyphen-separated)
4. THE System SHALL create new brands only with canonical names
5. THE System SHALL never create duplicate brand entries

### Requirement 4: Brand Mapping Configuration

**User Story:** As a developer, I want a centralized brand mapping configuration, so that I can easily add new brand variations.

#### Acceptance Criteria

1. THE System SHALL maintain a brand mapping dictionary in a dedicated utility module
2. THE mapping SHALL include common variations for major brands (Mercedes, BMW, Land Rover, etc.)
3. THE mapping SHALL be easily extensible for new brands
4. THE System SHALL provide a function to normalize any brand name string
5. THE System SHALL handle case-insensitive matching

### Requirement 5: API Brand Consistency

**User Story:** As a frontend developer, I want the API to return consistent brand names, so that the UI displays uniform data.

#### Acceptance Criteria

1. WHEN the API returns car data, THE System SHALL include the canonical brand name
2. WHEN the API returns brand lists, THE System SHALL include only canonical brands
3. THE System SHALL not expose brand name variations through any API endpoint
4. THE System SHALL maintain backward compatibility with existing API consumers
