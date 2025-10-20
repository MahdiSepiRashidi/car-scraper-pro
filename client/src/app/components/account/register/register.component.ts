import { Component, inject, OnInit } from '@angular/core';
import { AbstractControl, FormBuilder, FormControl, FormsModule, ReactiveFormsModule, ValidationErrors, ValidatorFn, Validators } from '@angular/forms';
import { COUNTRIES, Country } from '../../../models/country.model';
import parsePhoneNumberFromString, { AsYouType } from 'libphonenumber-js';
import { MatInputModule } from '@angular/material/input';
import { MatFormFieldModule } from '@angular/material/form-field';
import { NgClass } from '@angular/common';
import { MatIconModule } from '@angular/material/icon';
import { RequirementId } from '../../../models/password-type';
import { RouterModule } from '@angular/router';
import { ApiErrorMessage, RegisterRequest } from '../../../models/auth.model';
import { AuthService } from '../../../services/auth.service';
import { MatSnackBar } from '@angular/material/snack-bar';
import { HeaderComponent } from "../../header/header.component";

@Component({
  selector: 'app-register',
  imports: [
    MatIconModule, MatFormFieldModule, MatInputModule, ReactiveFormsModule, FormsModule, NgClass, RouterModule,
    HeaderComponent
  ],
  templateUrl: './register.component.html',
  styleUrl: './register.component.scss'
})
export class RegisterComponent implements OnInit {
  private _fb = inject(FormBuilder);
  private _authService = inject(AuthService);
  private _snackbar = inject(MatSnackBar);

  registerType: 'email' | 'phone' = 'email';
  stepType: number = 1;
  step: number = 1;
  showPassword: boolean = false;
  showConfirmPassword: boolean = false;
  passowrdStenghValue: number = 0;
  passwordNotMatch: boolean | undefined;
  countries: Country[] = COUNTRIES;
  filteredCountries: Country[] = [...COUNTRIES];
  selectedCountry!: Country;
  countryMenuOpen = false;
  countryQuery: string = '';

  registerFg = this._fb.group({
    emailCtrl: ['', [Validators.required, Validators.pattern(/^([\w\.\-]+)@([\w\-]+)((\.(\w){2,5})+)$/), Validators.maxLength(50)]],
  })

  registerWithPhoneFg = this._fb.group({
    phoneCtrl: ['', [Validators.required]],
  })

  securityFg = this._fb.group({
    passwordCtrl: ['', [
      Validators.required,
      Validators.minLength(8),
      Validators.maxLength(16),
      this.passwordPolicyValidator()
    ]],
    confirmPasswordCtrl: ['', [Validators.required, Validators.minLength(8), Validators.maxLength(16)]]
  })

  get EmailCtrl(): FormControl {
    return this.registerFg.get('emailCtrl') as FormControl;
  }

  get PhoneCtrl(): FormControl {
    return this.registerWithPhoneFg.get('phoneCtrl') as FormControl;
  }

  get PasswordCtrl(): FormControl {
    return this.securityFg.get('passwordCtrl') as FormControl;
  }

  get ConfirmPasswordCtrl(): FormControl {
    return this.securityFg.get('confirmPasswordCtrl') as FormControl;
  }

  get Password(): string {
    return this.PasswordCtrl.value || '';
  }

  get IsLongEnough(): boolean {
    return this.Password.length >= 8;
  }

  get HasUppercase(): boolean {
    return /[A-Z]/.test(this.Password);
  }

  get HasNumber(): boolean {
    return /[0-9]/.test(this.Password);
  }

  get HasSpecialChar(): boolean {
    return /[!@#$%^&*(),.?":{}|<>]/.test(this.Password);
  }

  ngOnInit(): void {
    this.countries = COUNTRIES;
    this.filteredCountries = [...this.countries];
    this.selectedCountry =
      this.countries.find(c => c.iso2 === 'AE') ?? this.countries[0];

    this.PhoneCtrl.addValidators(this.phoneByCountryValidator(() => this.selectedCountry.iso2));
    this.PhoneCtrl.updateValueAndValidity({ emitEvent: false });
  }

  register(): void {
    let userInput: RegisterRequest = {
      email: this.EmailCtrl.value,
      password: this.PasswordCtrl.value
    }

    if (this.PasswordCtrl.value === this.ConfirmPasswordCtrl.value) {
      this._authService.register(userInput).subscribe({
        error: (err) => {
          const apiError = err.error as ApiErrorMessage;
          const errorMessage = apiError.message || 'An unexpected error occurred';

          this._snackbar.open(errorMessage, 'Close', {
            verticalPosition: 'top',  
            horizontalPosition: 'center',
            duration: 7000
          })
        }
      })
    }
    else {
      this._snackbar.open('Password entries do not match!', 'Close', {
        verticalPosition: 'top',
        horizontalPosition: 'center',
        duration: 7000
      })
    }
  }

  requirements: { id: RequirementId; label: string }[] = [
    { id: 'len', label: 'At least 8 characters' },
    { id: 'upper', label: 'Contains an uppercase letter (A–Z)' },
    { id: 'num', label: 'Contains a number (0–9)' },
    { id: 'spec', label: 'Contains a special character (!@#$%^&*)' },
  ];

  setRegisterType(type: 'email' | 'phone'): void {
    this.registerType = type;
  }

  goToPhoneStep(): void {
    this.stepType = 2;
  }

  goToEmailStep(): void {
    this.stepType = 1;
  }

  requirementPassed(id: RequirementId): boolean {
    switch (id) {
      case 'len': return this.IsLongEnough;
      case 'upper': return this.HasUppercase;
      case 'num': return this.HasNumber;
      case 'spec': return this.HasSpecialChar;
    }
  }

  goToNextStep(): void {
    if (this.registerFg.valid)
      console.log('ok');

    this.step = 2
  }

  goToPrevStep(): void {
    this.step = 1;
  }

  filterCountries(): void {
    const q = (this.countryQuery || '').toLowerCase().trim();
    const list = this.countries ?? [];

    this.filteredCountries = !q
      ? [...list]
      : list.filter(c =>
        c.name.toLowerCase().includes(q) ||
        c.dialCode.includes(q) ||
        c.iso2.toLowerCase().includes(q)
      );
  }

  toggleCountryMenu(): void {
    this.countryMenuOpen ? this.closeCountry() : this.openCountryMenu();
  }

  openCountryMenu(): void {
    this.countryMenuOpen = true;

    this.resetCountryFilters();
  }

  closeCountry(): void {
    this.countryMenuOpen = false;

    this.resetCountryFilters();
  }

  selectCountry(country: Country): void {
    this.selectedCountry = country;
    this.closeCountry();
    this.formatOnType();

    this.PhoneCtrl.updateValueAndValidity({ emitEvent: false });
  }

  formatOnType(): void {
    const raw = (this.PhoneCtrl.value ?? '') as string;
    const cleaned = raw.replace(/[^\d+]/g, '');
    const typer = new AsYouType(this.selectedCountry.iso2 as any);
    const formated = typer.input(cleaned);
    this.PhoneCtrl.setValue(formated, { emitEvent: false });
    this.PhoneCtrl.updateValueAndValidity({ emitEvent: false });
  }

  getE164(): string | null {
    const raw = (this.PhoneCtrl.value ?? '') as string;
    const num = parsePhoneNumberFromString(raw, this.selectedCountry.iso2 as any);

    return num?.isValid() ? num.number : null;
  }

  togglePassword() {
    this.showPassword = !this.showPassword;
  }

  toggleConfirmPassword() {
    this.showConfirmPassword = !this.showConfirmPassword;
  }

  passwordStrength(password: string): number {
    let strength = 0;
    if (password.length >= 8) strength++;
    if (/[A-Z]/.test(password)) strength++
    if (/[0-9]/.test(password)) strength++
    if (/[!@#$%^&*(),.?":{}|<>]/.test(password)) strength++;
    return strength;
  }

  getStrengthColor(strength: number): string {
    switch (strength) {
      case 0:
      case 1:
        return 'weak';
      case 2:
      case 3:
        return 'medium';
      case 4:
        return 'strong';
      default:
        return 'none';
    }
  }

  getStrengthText(strength: number): string {
    switch (strength) {
      case 0:
      case 1:
        return 'Weak';
      case 2:
      case 3:
        return 'Medium';
      case 4:
        return 'Strong';
      default:
        return '';
    }
  }

  private resetCountryFilters(): void {
    this.countryQuery = '';

    this.filteredCountries = [...this.countries];
  }

  private phoneByCountryValidator(getRegion: () => string): ValidatorFn {
    return (control: AbstractControl): ValidationErrors | null => {
      const raw = (control.value ?? '') as string;

      if (!raw.trim()) return null;

      const region = getRegion();
      const num = parsePhoneNumberFromString(raw, region as any);

      return num?.isValid() ? null : { invalidPhone: true };
    }
  }

  private passwordPolicyValidator(): ValidatorFn {
    const upperRe = /[A-Z]/;
    const numRe = /[0-9]/;
    const specialRe = /[!@#$%^&*(),.?":{}|<>]/;

    return (control: AbstractControl): ValidationErrors | null => {
      const value = (control.value ?? '') as string;
      if (!value) return null;

      const errors: ValidationErrors = {};
      if (!upperRe.test(value)) errors['noUppercase'] = true;
      if (!numRe.test(value)) errors['noNumber'] = true;
      if (!specialRe.test(value)) errors['noSpecial'] = true;

      return Object.keys(errors).length ? errors : null;
    };
  }

  private passwordsMatchValidator(): ValidatorFn {
    return (group: AbstractControl): ValidationErrors | null => {
      const pass = group.get('passwordCtrl')?.value;
      const confirm = group.get('confirmPasswordCtrl')?.value;
      if (!pass || !confirm) return null;
      return pass === confirm ? null : { passwordsNotMatch: true };
    };
  }
}
