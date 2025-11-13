import { Component } from '@angular/core';
import { HeaderComponent } from '../header/header.component';
import { HeroSearchComponent } from '../hero-search/hero-search.component';

@Component({
  selector: 'app-home',
  standalone: true,
  imports: [HeaderComponent, HeroSearchComponent],
  templateUrl: './home.component.html',
  styleUrl: './home.component.scss',
})
export class HomeComponent {

}