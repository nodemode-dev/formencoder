import { startApp } from './app/app';
import { hideBrowserMenu } from './ui/browser-menu';
import { bootScale, syncScale } from './ui/ui-scale';

hideBrowserMenu();
bootScale();
void syncScale();
startApp();
