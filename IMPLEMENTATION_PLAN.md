# Car Scraper Pro - Implementation Plan

**Created**: 2025-11-23
**Branch**: `fix/codebase-cleanup`
**Status**: Ready for implementation

---

## Safety Strategy

### Rollback Options
```bash
# Quick revert (abandon all changes)
git checkout master

# Partial revert (specific commit)
git revert <commit-hash>

# View all changes
git diff master..fix/codebase-cleanup
```

---

## Phase 1: Quick Bug Fixes

### 1.1 Fix "colros" typo
**File**: `apps/wizard/views.py:254`
**Change**: `"colros"` → `"colors"`
**Risk**: Low
**Test**: Call `/api/v1/landing/wizard/colors` endpoint

### 1.2 Fix SooqCars mapper missing `super().__init__()`
**File**: `apps/scrapers/mappers/sooqcars_mapper.py`
**Change**: Add `super().__init__()` call in `SooqCarsFieldMapper.__init__`
**Risk**: Medium (could affect scraping)
**Test**: Run SooqCars scraper on 1 page

### 1.3 Fix `validate_mapped_data` return type
**File**: `apps/scrapers/mappers/sooqcars_mapper.py`
**Change**: Return `Tuple[bool, List[str]]` instead of `bool`
**Risk**: Low
**Test**: Run SooqCars scraper

### 1.4 Fix hardcoded year 2025
**Files**:
- `apps/scrapers/mappers/opensooq_mapper.py:512`
- `apps/scrapers/mappers/dubizzle_mapper.py:464`
- `apps/scrapers/mappers/sooqcars_mapper.py:597`
**Change**: Replace `2025` with `timezone.now().year + 1`
**Risk**: Low

---

## Phase 2: Delete Dead Code

### 2.1 Delete `apps/api/views/landing_wizard.py`
**Reason**: Never routed, WizardViewSet handles all wizard endpoints
**Also**: Remove import from `apps/api/urls.py`
**Risk**: Low (verified unused)
**Verification**:
```bash
grep -r "landing_wizard" --include="*.py"
# Should only find the import in urls.py
```

### 2.2 Delete `apps/api/conversation_agent.py`
**Reason**: Never imported/called, `conversation_agent_adk.py` is active
**Risk**: Low (verified unused)
**Verification**:
```bash
grep -r "from apps.api.conversation_agent import" --include="*.py"
grep -r "from apps.api import conversation_agent" --include="*.py"
# Should return nothing
```

### 2.3 Remove duplicate serializer
**File**: `apps/wizard/serializers.py`
**Change**: Delete `CityResponseSerializer` (lines 99-100), keep `CitiesResponseSerializer`
**Risk**: Low
**Verification**: Search for usages of `CityResponseSerializer`

---

## Phase 3: Standardize Platform Names

### 3.1 Audit platform name usage
```bash
grep -rn "Dubizzle\|SooqCars\|OpenSooq" --include="*.py" | grep -v "__pycache__"
```

### 3.2 Update to lowercase
All platform references should use:
- `dubizzle` (not `Dubizzle`)
- `opensooq` (not `OpenSooq`)
- `sooqcars` (not `SooqCars`)

**Risk**: Medium (affects filtering)
**Test**: Wizard endpoints with platform filter

---

## Phase 4: OpenSooq Image Enhancement

### 4.1 Current behavior
OpenSooq extracts images from JSON-LD on listing pages only (0-1 images typically)

### 4.2 Desired behavior
Visit each car's detail page to extract full image gallery (like Dubizzle does)

### 4.3 Implementation
**File**: `apps/scrapers/services/opensooq_scraper.py`

```python
def extract_car_data(self, listing_url: str) -> Optional[Dict[str, Any]]:
    """Visit detail page and extract full car data including images."""
    # 1. Fetch detail page HTML
    # 2. Parse JSON-LD for basic data
    # 3. Extract image gallery from HTML:
    #    - Look for image carousel/gallery elements
    #    - Look for og:image meta tags
    #    - Look for lazy-loaded image URLs
    # 4. Return merged data
```

**Key selectors to try**:
- `img[data-src]` - Lazy-loaded images
- `.gallery-image`, `.slider-image` - Gallery containers
- `meta[property="og:image"]` - Open Graph images
- Script tags with JSON image arrays

**Risk**: Medium (new feature)
**Test**: Scrape 5-10 cars and verify images

---

## Phase 5: Fix Thread Safety

### 5.1 Fix `get_brand_matcher()` singleton
**File**: `apps/api/brand_matcher.py:184-194`
**Change**: Add threading.Lock
```python
import threading
_brand_matcher_lock = threading.Lock()
_brand_matcher: Optional[BrandMatcher] = None

def get_brand_matcher() -> BrandMatcher:
    global _brand_matcher
    if _brand_matcher is None:
        with _brand_matcher_lock:
            if _brand_matcher is None:  # Double-check
                _brand_matcher = BrandMatcher()
                _brand_matcher.load_brands()
    return _brand_matcher
```

### 5.2 Fix ADK singletons
**File**: `apps/api/conversation_agent_adk.py:27-37`
Same pattern as above.

---

## Phase 6: Fix Bare Except Clauses

### Locations to fix:
1. `apps/cars/tasks.py:492` → `except (json.JSONDecodeError, TypeError, KeyError):`
2. `apps/cars/management/commands/fix_data_validation.py:55` → `except Exception as e:`
3. `apps/scrapers/management/commands/fix_data_flow.py:468, 570` → Specify exception types
4. `apps/scrapers/management/commands/debug_data_flow.py:271, 938` → Specify exception types

---

## Phase 7: Commit Strategy

### Commit 1: Documentation
```bash
git add CODEBASE_FORENSICS_REPORT.md IMPLEMENTATION_PLAN.md
git commit -m "Add codebase forensics report and implementation plan"
```

### Commit 2: Quick bug fixes
```bash
git add apps/wizard/views.py apps/scrapers/mappers/*.py
git commit -m "Fix typos, missing super(), hardcoded years"
```

### Commit 3: Delete dead code
```bash
git rm apps/api/views/landing_wizard.py apps/api/conversation_agent.py
git add apps/api/urls.py
git commit -m "Remove dead code: unused wizard views and conversation agent"
```

### Commit 4: Standardization
```bash
git add apps/
git commit -m "Standardize platform names to lowercase"
```

### Commit 5: Thread safety
```bash
git add apps/api/brand_matcher.py apps/api/conversation_agent_adk.py
git commit -m "Fix thread-unsafe singleton patterns"
```

### Commit 6: OpenSooq images (separate PR recommended)
```bash
git add apps/scrapers/services/opensooq_scraper.py
git commit -m "Add detail page scraping for OpenSooq images"
```

---

## Testing Checklist

- [ ] Run Django tests: `python manage.py test`
- [ ] Test wizard endpoints: makes, models, years, body-types, colors, cities
- [ ] Test scraper on 1 page each: Dubizzle, OpenSooq, SooqCars
- [ ] Test conversation agent endpoint
- [ ] Verify no import errors on startup

---

## Merge Strategy

1. Create PR from `fix/codebase-cleanup` to `master`
2. Request review if applicable
3. Run full test suite
4. Merge with squash or regular merge
5. Deploy to staging first if available

---

*Plan created by Claude Code - Ready for execution*
