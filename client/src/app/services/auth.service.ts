import { HttpClient } from '@angular/common/http';
import { inject, Injectable, PLATFORM_ID, signal } from '@angular/core';
import { AuthResponse, LoginRequest, LoginResponse, RegisterRequest, RegisterResponse } from '../models/auth.model';
import { map, Observable } from 'rxjs';
import { MatSnackBar } from '@angular/material/snack-bar';
import { isPlatformBrowser } from '@angular/common';
import { Router } from '@angular/router';

@Injectable({
  providedIn: 'root'
})
export class AuthService {
  private _http = inject(HttpClient);
  private _platfromId = inject(PLATFORM_ID);
  private _snackbar = inject(MatSnackBar);
  private _router = inject(Router);

  loggedInUserSig = signal<AuthResponse | null>(null);

  register(request: RegisterRequest): Observable<AuthResponse | null> {
    return this._http.post<AuthResponse>('https://www.boomdeal.net/api/auth/register', request)
      .pipe(map(res => {
        if (res) {
          this.setCurrentUser(res);

          this._snackbar.open(res.message, 'Close', {
            verticalPosition: 'top',
            horizontalPosition: 'center',
            duration: 7000
          })

          this._router.navigateByUrl('/');
        }

        return null;
      }))
  }

  login(request: LoginRequest): Observable<AuthResponse | null> {
    return this._http.post<AuthResponse>('https://www.boomdeal.net/api/auth/login', request)
      .pipe(map(res => {
        if (res) {
          this.setCurrentUser(res);

          this._snackbar.open(res.message, 'Close', {
            verticalPosition: 'top',
            horizontalPosition: 'center',
            duration: 7000
          });

          this._router.navigateByUrl('/');
        }

        return null;
      }));
  }

  setCurrentUser(loggedInUser: AuthResponse): void {
    this.loggedInUserSig.set(loggedInUser);

    if (isPlatformBrowser(this._platfromId)) {
      localStorage.setItem('loggedInUser', JSON.stringify(loggedInUser));
    }
  }

  logout(): void {
    this.loggedInUserSig.set(null);

    if (isPlatformBrowser(this._platfromId)) {
      localStorage.clear();
    }

    this._snackbar.open('Logged out successfully — see you soon 👋', 'Close', {
      verticalPosition: 'top',
      horizontalPosition: 'center',
      duration: 7000
    });
  }
}
