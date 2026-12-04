import { $ } from './util.js';
import './tabs.js';
import './upload.js';
import './edit.js';
import './search.js';
import './screen.js';
import './preview.js';
import './map-detail.js';
import './sessions.js';
import './session-play.js';
import './settings.js';
import './note.js';
import './effects.js';

$('sort').addEventListener('change', e => e.target.form.submit());
