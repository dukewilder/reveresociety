# reveresociety.org

This repository is the whole website of The Revere Society. GitHub Pages publishes whatever is on the **main** branch at https://reveresociety.org, usually within a minute or two of a change.

## Addresses

Every page opens without .html on the end. reveresociety.org/about shows about.html, and reveresociety.org/principles/no-crowns shows principles/no-crowns.html. Link to pages that way.

| Address | File | Page |
| --- | --- | --- |
| / | index.html | Home |
| /principles/ | principles/index.html | The Five Principles |
| /principles/no-crowns (and the other four) | principles/*.html | One page for each principle |
| /about | about.html | About the Society |
| /why-revere | why-revere.html | Why Revere |
| /newsletter | newsletter.html | The Midnight Ride |
| /take-action | take-action.html | Keep the watch |
| /emergencies | emergencies.html | Emergencies in force |
| /library | library.html | Read the originals |
| /faq | faq.html | Questions and answers |
| /press | press.html | Press. The logo files are in **img/logos/**. |
| /join | join.html | Add your name |
| /tip | tip.html | Send a tip |
| /contact | contact.html | Contact |
| /privacy and /terms | privacy.html, terms.html | Privacy policy and terms of use |
| /links | links.html | The page for every social bio |
| /welcome, /subscribed, /message-sent, /tip-received | the matching .html files | Where each form lands |
| (any address that doesn't exist) | 404.html | Page not found |

principles.html only forwards old links to /principles/. Leave it in place.

## Changing a page

1. Open the page's file in this repository on GitHub (for example **about.html**).
2. Click the pencil icon, make the change and click **Commit changes**.
3. Wait a minute or two and refresh the site.

Every page is plain HTML. The styles are in **css/site.css** and the small script is in **js/site.js**. For anything bigger than a word or two, ask Claude to make the change, since the pages are built from one set of templates.

## The social bio link

Put **reveresociety.org/links** in the bio on every platform. It opens a page made for phones, with one button for each part of the site.

## Emergencies in force

The list on /emergencies comes from the Brennan Center's running list of national emergencies. The page shows the date the Brennan Center last updated it and the date it was last checked. When a president declares, renews or ends an emergency, ask Claude to "refresh the emergencies list". The ages on the page (47 years and so on) count up on their own.

## The forms

Web3Forms emails every submission to the Society's inbox: Add your name, The Midnight Ride, Send a tip and Contact. The access key is in **js/config.js**. Web3Forms marks it as safe to show in a public page. To send the forms somewhere else, make a new key at web3forms.com and paste it between the quote marks in that file.

The Midnight Ride's signup moves to Substack once the publication exists. Anyone who signed up before then can be imported into Substack from a list of addresses.

## The domain

The domain is registered at GoDaddy. Its DNS records point at GitHub Pages:

- Four **A** records for **@**: 185.199.108.153, 185.199.109.153, 185.199.110.153 and 185.199.111.153
- One **CNAME** record for **www**: dukewilder.github.io

The **CNAME** file in this repository tells GitHub the site's address. Keep it, and keep the hidden **.nojekyll** file too.

## The email address

The site lists contact@reveresociety.org. Set that address up in GoDaddy (email or forwarding) so messages reach you.
