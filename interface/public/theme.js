// Appliqué avant l'affichage pour éviter un éclair de la mauvaise couleur.
document.documentElement.classList.toggle('sombre', localStorage.getItem('theme') !== 'clair');
