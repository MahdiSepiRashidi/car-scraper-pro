import { Component } from '@angular/core';
import { MatDialogModule } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';

@Component({
  selector: 'app-auto-check-dialog',
  standalone: true,
  imports: [MatDialogModule, MatButtonModule],
  templateUrl: './auto-check-dialog.component.html',
  styleUrls: ['./auto-check-dialog.component.scss'],
})
export class AutoCheckDialogComponent { }
