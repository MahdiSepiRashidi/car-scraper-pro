import { Component, inject, OnInit } from '@angular/core';
import { FormBuilder, FormControl, FormsModule, ReactiveFormsModule, Validators } from '@angular/forms';
import { LoginMethod } from '../../../models/login.model';
import { MatIconModule } from '@angular/material/icon';
import { NgClass } from '@angular/common';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { COUNTRIES, Country } from '../../../models/country.model';
import { AsYouType, parsePhoneNumberFromString } from 'libphonenumber-js';
import { AbstractControl, ValidationErrors, ValidatorFn } from '@angular/forms';
import { RouterModule } from '@angular/router';
import { ApiErrorMessage, LoginRequest } from '../../../models/auth.model';
import { AuthService } from '../../../services/auth.service';
import { take } from 'rxjs';
import { MatSnackBar } from '@angular/material/snack-bar';
import { HeaderComponent } from "../../header/header.component";

@Component({
  selector: 'app-login',
  imports: [
    MatIconModule, NgClass, MatFormFieldModule, MatInputModule, ReactiveFormsModule, FormsModule, RouterModule,
    HeaderComponent
  ],
  templateUrl: './login.component.html',
  styleUrl: './login.component.scss'
})
export class LoginComponent implements OnInit {
  private _fB = inject(FormBuilder);
  private _authService = inject(AuthService);
  private _snackbar = inject(MatSnackBar);

  step = 1;
  loginType: 'email' | 'phone' = 'email';
  showPassword = false;
  countries: Country[] = COUNTRIES;
  filteredCountries: Country[] = [...COUNTRIES];
  selectedCountry!: Country;
  countryMenuOpen = false;
  countryQuery: string = '';

  loginWithEmailFg = this._fB.group({
    emailCtrl: ['', [Validators.required, Validators.pattern(/^([\w\.\-]+)@([\w\-]+)((\.(\w){2,5})+)$/), Validators.maxLength(50)]],
    passwordCtrl: ['', [Validators.required, Validators.minLength(8), Validators.maxLength(16)]]
  })

  loginWithPhoneFg = this._fB.group({
    phoneCtrl: ['', [Validators.required]]
  })

  get EmailCtrl(): FormControl {
    return this.loginWithEmailFg.get('emailCtrl') as FormControl;
  }

  get PasswordCtrl(): FormControl {
    return this.loginWithEmailFg.get('passwordCtrl') as FormControl;
  }

  get PhoneCtrl(): FormControl {
    return this.loginWithPhoneFg.get('phoneCtrl') as FormControl;
  }

  ngOnInit(): void {
    this.countries = COUNTRIES;
    this.filteredCountries = [...this.countries];
    this.selectedCountry =
      this.countries.find(c => c.iso2 === 'AE') ?? this.countries[0];

    this.PhoneCtrl.addValidators(this.phoneByCountryValidator(() => this.selectedCountry.iso2));
    this.PhoneCtrl.updateValueAndValidity({ emitEvent: false });
  }

  login(): void {
    let userInput: LoginRequest = {
      email: this.EmailCtrl.value,
      password: this.PasswordCtrl.value,
      remember_me: true
    }

    this._authService.login(userInput).subscribe({
      error: (err) => {
        const apiError = err.error as ApiErrorMessage;
        const errorMessage = apiError.message || 'An unexpected error occurred';

        this._snackbar.open(errorMessage, 'Close', {
          horizontalPosition: 'center',
          verticalPosition: 'top',
          duration: 7000
        })
      }
    });
  }

  setLoginType(type: 'email' | 'phone'): void {
    this.loginType = type;
  }

  goToNextStep(): void {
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
}
