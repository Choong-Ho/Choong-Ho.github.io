
document.addEventListener('dragstart', event => {
  if (event.target.closest?.('button,a[href],summary,[role="button"],[role="tab"],[role="radio"],input[type="button"],input[type="submit"],input[type="reset"]')) event.preventDefault();
});
