# reveresociety.org

This repository is the whole website of The Revere Society. GitHub Pages publishes whatever is on the **main** branch at https://reveresociety.org, usually within a minute or two of a change.

## Changing a page

1. Open the page's file in this repository on GitHub (for example **about.html**).
2. Click the pencil icon, make the change and click **Commit changes**.
3. Wait a minute or two and refresh the site.

Every page is plain HTML. The styles are in **css/site.css** and the small script is in **js/site.js**.

## The pages

| File | Page |
| --- | --- |
| index.html | Home |
| principles.html | The Five Principles |
| principles/*.html | One page for each principle |
| about.html | About the Society |
| why-revere.html | Why Revere |
| newsletter.html | The Midnight Ride |
| take-action.html | Keep the watch |
| faq.html | Questions and answers |
| press.html | Press, with the logo files in **press/** |
| join.html | Add your name |
| contact.html | Contact |
| privacy.html | Privacy policy |
| welcome.html, subscribed.html, message-sent.html | Where each form lands |
| 404.html | Page not found |

## The forms

Web3Forms emails every submission to the Society's inbox. The access key is in **js/config.js**. Web3Forms marks it as safe to show in a public page. To send the forms somewhere else, make a new key at web3forms.com and paste it between the quote marks in that file.

## The domain

The domain is registered at GoDaddy. Its DNS records point at GitHub Pages:

- Four **A** records for **@**: 185.199.108.153, 185.199.109.153, 185.199.110.153 and 185.199.111.153
- One **CNAME** record for **www**: dukewilder.github.io

The **CNAME** file in this repository tells GitHub the site's address. Keep it, and keep the hidden **.nojekyll** file too.

## The email address

The site lists contact@reveresociety.org. Set that address up in GoDaddy (email or forwarding) so messages reach you.
