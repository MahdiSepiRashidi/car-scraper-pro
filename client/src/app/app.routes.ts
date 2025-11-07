import { Routes } from '@angular/router';
import { HomeComponent } from './components/home/home.component';
import { AboutUsComponent } from './components/about-us/about-us.component';
import { PriceComponent } from './components/price/price.component';
import { HowItWorkComponent } from './components/how-it-works/how-it-works.component';
import { LoginComponent } from './components/account/login/login.component';
import { RegisterComponent } from './components/account/register/register.component';
import { AnalysisComponent } from './components/analysis/analysis.component';
import { CarWizardComponent } from './components/car-wizard/car-wizard.component';

export const routes: Routes = [
    { path: '', component: HomeComponent },
    { path: 'about-us', component: AboutUsComponent },
    { path: 'price', component: PriceComponent },
    { path: 'how-it-works', component: HowItWorkComponent },
    { path: 'account/login', component: LoginComponent },
    { path: 'account/register', component: RegisterComponent },
    { path: 'analysis', component: AnalysisComponent },
    { path: 'car-wizard', component: CarWizardComponent },
    { path: '**', redirectTo: '' },
];