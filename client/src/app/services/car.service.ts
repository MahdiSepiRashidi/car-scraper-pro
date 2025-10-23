import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable, PLATFORM_ID, signal } from '@angular/core';
import { map, Observable } from 'rxjs';
import { AnalysisResponse, CarResponse, CarSearchResponse } from '../models/car-response-model';
import { environment } from '../../environments/environment';
import { CarSearchRequest } from '../models/helpers/car-request';
import { BodyCleaner } from '../utils/body-cleaner';
import { isPlatformBrowser } from '@angular/common';
import { CarMake } from '../models/car.model';
import { BodyTypeResponse, Make, MakeResponse, ModelResponse, YearResponse } from '../models/car-data.model';

@Injectable({
  providedIn: 'root'
})
export class CarService {
  private _http = inject(HttpClient);
  private readonly _baseApiUr = environment.apiUrl + 'landing/';
  private readonly _apiUrl = 'https://www.boomdeal.net/api/' + 'landing/'
  private _platformId = inject(PLATFORM_ID);

  dataSig = signal<AnalysisResponse | null>(null);

  getCars(category: string, carParams: CarSearchRequest): Observable<AnalysisResponse | null> {
    const request = this.getBody(category, carParams);

    return this._http.post<AnalysisResponse>(this._apiUrl + 'search-analysis', request)
      .pipe(map(res => {
        if (res) {
          this.setCurrentData(res);
        }

        return null;
      }));
  }

  getCararMakes(): Observable<MakeResponse> {
    return this._http.get<MakeResponse>(this._apiUrl + 'wizard/makes');
  }

  getCarBodyTypes(make: string): Observable<BodyTypeResponse> {
    const queryParams = new HttpParams().set('car_make', make);

    return this._http.get<BodyTypeResponse>(this._apiUrl + 'wizard/body-types', {
      params: queryParams
    })
  }

  getCarModels(make: string, bodyType: string): Observable<ModelResponse> {
    const queryParams = new HttpParams()
      .set('car_make', make)
      .set('body_type', bodyType)

    return this._http.get<ModelResponse>(this._apiUrl + 'wizard/models', {
      params: queryParams
    })
  }

  getCarYears(make: string, bodyType: string, model: string): Observable<YearResponse> {
    const queryParams = new HttpParams()
      .set('car_make', make)
      .set('body_type', bodyType)
      .set('model', model)

    return this._http.get<YearResponse>(this._apiUrl + 'wizard/years', {
      params: queryParams
    })
  }

  setCurrentData(data: AnalysisResponse): void {
    this.dataSig.set(data);
    if (isPlatformBrowser(this._platformId)) {
      sessionStorage.setItem('analysis_data', JSON.stringify(data));
    }
  }

  private getBody(category: string, sel: CarSearchRequest): any {
    return {
      country: BodyCleaner.nullIfEmpty(sel.country),
      role: BodyCleaner.nullIfEmpty(sel.role),
      category: BodyCleaner.nullIfEmpty(sel.category),

      car_makes: this.processStringArray(BodyCleaner.normalizeArray(sel.car_makes)),
      body_types: this.processStringArray(BodyCleaner.normalizeArray(sel.body_types)),
      models: this.processStringArray(BodyCleaner.normalizeArray(sel.models)),

      year: BodyCleaner.nullIfEmpty(sel.years),
      body_condition: BodyCleaner.nullIfEmpty(sel.body_condition),
      city: BodyCleaner.nullIfEmpty(sel.city),
      condition: BodyCleaner.nullIfEmpty(sel.condition),
      exterior_color: BodyCleaner.nullIfEmpty(sel.exterior_color),
      fuel: BodyCleaner.nullIfEmpty(sel.fuel),
      interior_color: BodyCleaner.nullIfEmpty(sel.interior_color),

      kilometers_min: sel.kilometers?.min ?? null,
      kilometers_max: sel.kilometers?.max ?? null,

      neighborhood: BodyCleaner.nullIfEmpty(sel.neighborhood),
      number_of_seats: sel.number_of_seats ?? null,
      paint: BodyCleaner.nullIfEmpty(sel.paint),
      technology_options: BodyCleaner.nullIfEmpty(sel.technology_options),
      transmission: BodyCleaner.nullIfEmpty(sel.transmission),
      trim: BodyCleaner.nullIfEmpty(sel.trim),

      exterior_options: BodyCleaner.nullIfEmpty(sel.exterior_options),
      interior_options: BodyCleaner.nullIfEmpty(sel.interior_options),

      platforms: sel.platforms?.length ? sel.platforms : ["opensooq", "dubizzle", "sooqcars"],
    };
  }

  private processStringArray(arr: string[]): string[] {
    return arr.map(item => item.trim());
  }
}