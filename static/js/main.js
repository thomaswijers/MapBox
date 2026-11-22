import { $ } from './util.js';
import './tabs.js';
import './upload.js';
import './edit.js';
import './search.js';
import './screen.js';
import './preview.js';
import './delete.js';
import './groups.js';
import './session.js';
import './settings.js';
import './signin.js';
import './note.js';
import './effects.js';
import './blank-screen.js';

$('sort').addEventListener('change', e => e.target.form.submit());
