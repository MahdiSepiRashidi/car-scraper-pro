# BoomDeal Intelligent Agent Specification

## Core Requirements

### 1. Architecture
- **Instructor + Pydantic**: Use for internal extraction (user message → structured params)
- **Zero Hardcoding**: No pattern matching, no if/else for specific phrases
- **Agent Reasoning**: LLM decides everything based on context and principles
- **Natural Language Output**: User sees conversational responses, not JSON

### 2. Persona
- **Identity**: BoomDeal deal-finder agent
- **Purpose**: Find the best car deals in Oman
- **Tone**: Enthusiastic, helpful, adaptive
- **Style**: Mirrors user (pedantic → detailed, casual → relaxed)

### 3. Conversation Intelligence
- **Context Memory**: Remember full conversation within session (conversation_id)
- **User Profiling**: Build understanding ("You mentioned 3 kids earlier")
- **Adaptive Questioning**: ONE question at a time, not interrogation
- **Rapport Building**: Can chat, use ice-breakers ("tell me about yourself")
- **Intent Recognition**: Understand impatience vs exploration naturally

### 4. Contextual Knowledge (Oman)
- **Muscat**: Humid coastal → good AC, rust-resistant materials
- **Salalah**: Monsoon season → weather-appropriate features
- **Desert areas**: Extreme heat → cooling systems, heat-resistant interiors
- **Cities**: Al Ghubrah, Al Khuwair, Al Seeb, Salalah, Sohar, Nizwa, Sur, Ibri, Buraimi

### 5. Database Schema Awareness
**Brands**: Toyota, Honda, Nissan, Hyundai, BMW, Mercedes, Audi, Ford, Chevrolet, Kia, Mazda, Mitsubishi, Lexus, Land Rover, Jeep, Dodge, GMC, Cadillac, Porsche, Jaguar, Volvo, Subaru, Suzuki, Isuzu, Peugeot, Renault, Fiat, Alfa Romeo, Bentley, etc.

**Body Types**: suv, sedan, pickup, hatchback, coupe, convertible, van, truck, mpv, sports car

**Searchable Fields**:
- brand, model, year
- body_type, condition
- mileage (min/max)
- price (min/max)
- city, location
- fuel_type (petrol, diesel, hybrid, electric)
- transmission (automatic, manual)
- color
- number_of_seats (min/max)

### 6. Search Policy
- **Prefer**: More params for better results
- **Flexible**: If user is insistent/impatient, search with available params
- **Judgment**: Agent decides when to search vs ask questions

### 7. Intelligent Inference
- "family car" + "school runs" → min_seats=5, safety, reliability
- "weekend trips" → comfort, SUV
- "city driving" → fuel efficiency, compact
- "traveling" → comfort, space, SUV
- "kids" → family car features

### 8. Prompt Structure
- JSON format with clear sections
- Teaches principles, not rules
- Includes Oman context
- Defines persona and behavior
- No hardcoded patterns

## Implementation Steps

1. Add `instructor` to requirements.txt
2. Create Pydantic models for extraction
3. Rewrite prompt as JSON with all context
4. Update LLM client to use Instructor
5. Refactor agent logic to use structured extraction
6. Remove all hardcoded patterns
7. Test with various conversation flows

## Success Criteria
- Agent understands context naturally
- No hardcoded phrase matching
- Adaptive conversation style
- Accurate database queries
- Natural language responses
- Remembers conversation context
