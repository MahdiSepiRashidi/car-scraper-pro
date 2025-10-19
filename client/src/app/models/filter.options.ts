export interface OptionItem {
    label: string;
    value: string;
}

// Body Condition
export const BODY_CONDITION_OPTIONS: OptionItem[] = [
    { label: "Any", value: "" },
    { label: 'Excellent', value: 'excellent' },
    { label: 'Good', value: 'good' },
    { label: 'Fair', value: 'fair' },
    { label: 'Poor', value: 'poor' },
    { label: 'Other', value: 'other' },
];

// Body Type
export const BODY_TYPE_OPTIONS: OptionItem[] = [
    { label: "Any", value: "" },
    { label: 'Sedan', value: 'sedan' },
    { label: 'SUV', value: 'suv' },
    { label: 'Estate', value: 'estate' },
    { label: 'Hatchback', value: 'hatchback' },
    { label: 'Pickup', value: 'pickup' },
    { label: 'Sports Car', value: 'sports_car' },
    { label: 'Small city car', value: 'small_city_car' },
    { label: 'Other', value: 'other' },
];

// Paint Condition
export const PAINT_CONDITION_OPTIONS: OptionItem[] = [
    { label: "Any", value: "" },
    { label: 'Original', value: 'original' },
    { label: 'Partialy Repainted', value: 'partially_repainted' },
    { label: 'Totally Repainted', value: 'totally_repainted' },
    { label: 'Other', value: 'other' },
];

// Overall Condition
export const OVERALL_CONDITION_OPTIONS: OptionItem[] = [
    { label: "Any", value: "" },
    { label: 'New', value: 'new' },
    { label: 'Used', value: 'used' },
];

// Exterior / Interior Color 
export const COLOR_OPTIONS: OptionItem[] = [
    { label: "Any", value: "" },
    { label: 'White', value: 'white' },
    { label: 'Black', value: 'black' },
    { label: 'Silver', value: 'silver' },
    { label: 'Gray', value: 'gray' },
    { label: 'Red', value: 'red' },
    { label: 'Blue', value: 'blue' },
    { label: 'Green', value: 'green' },
    { label: 'Brown', value: 'brown' },
    { label: 'Gold', value: 'gold' },
    { label: 'Orange', value: 'orange' },
    { label: 'Yellow', value: 'yellow' },
    { label: 'Purple', value: 'purple' },
];

// Fuel Type
export const FUEL_TYPE_OPTIONS: OptionItem[] = [
    { label: "Any", value: "" },
    { label: 'Petrol', value: 'petrol' },
    { label: 'Diesel', value: 'diesel' },
    { label: 'Hybrid', value: 'hybrid' },
    { label: 'Electric', value: 'electric' },
    { label: 'CNG', value: 'cng' },
    { label: 'LPG', value: 'lpg' },
];

// Transmission
export const TRANSMISSION_OPTIONS: OptionItem[] = [
    { label: "Any", value: "" },
    { label: 'Manual', value: 'manual' },
    { label: 'Automatic', value: 'automatic' },
    { label: 'CVT', value: 'cvt' },
    { label: 'Semi-Automatic', value: 'semi_automatic' },
];

// Cities (Oman)
export const CITY_OPTIONS: OptionItem[] = [
    { label: "Any", value: "" },
    { label: 'Muscat', value: 'muscat' },
    { label: 'Seeb', value: 'seeb' },
    { label: 'Salalah', value: 'salalah' },
    { label: 'Bawshar', value: 'bawshar' },
    { label: 'Sohar', value: 'sohar' },
    { label: 'As Suwayq', value: 'as_suwayq' },
    { label: 'Ibri', value: 'ibri' },
    { label: 'Nizwa', value: 'nizwa' },
    { label: 'Duqm', value: 'duqm' },
    { label: 'Ruwi', value: 'ruwi' },
    { label: 'Others', value: 'others' },
];