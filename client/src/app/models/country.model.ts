export interface Country {
    iso2: string;
    name: string;
    dialCode: string;
    emoji: string;
    sample: string;
}

export const COUNTRIES: Country[] = [
    { iso2: 'AE', name: 'United Arab Emirates', dialCode: '971', emoji: '🇦🇪', sample: '50 123 4567' },
    { iso2: 'QA', name: 'Qatar', dialCode: '974', emoji: '🇶🇦', sample: '3312 3456' },
    { iso2: 'OM', name: 'Oman', dialCode: '968', emoji: '🇴🇲', sample: '9212 3456' },
    { iso2: 'KW', name: 'Kuwait', dialCode: '965', emoji: '🇰🇼', sample: '5512 3456' },
    { iso2: 'SA', name: 'Saudi Arabia', dialCode: '966', emoji: '🇸🇦', sample: '50 123 4567' },
    { iso2: 'BH', name: 'Bahrain', dialCode: '973', emoji: '🇧🇭', sample: '3412 3456' },
];
