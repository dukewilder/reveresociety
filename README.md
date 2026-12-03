# reveresociety.org

This repository is the whole website of The Revere Society. GitHub Pages publishes whatever is on the **main** branch at https://reveresociety.org, usually within a minute or two of a change.

## Addresses

Every page opens without .html on the end. reveresociety.org/about shows about.html, and reveresociety.org/principles/no-crowns shows principles/no-crowns.html. Link to pages that way.

| Address | File | Page |
| --- | --- | --- |
| / | index.html | Home |
| /principles/ | principles/index.html | The Five Principles |
| /principles/no-crowns (and the other four) | principles/*.html | One page for each principle |
| /about | about.html | About The Revere Society |
| /why-revere | why-revere.html | Why Revere |
| /newsletter | newsletter.html | The Midnight Ride |
| /take-action | take-action.html | Take Action, with all five tools |
| /lock-it-down | lock-it-down.html | Tool I. Ten steps to protect your identity, money, and privacy |
| /have-your-say | have-your-say.html | Tool II. Federal rules open for public comment |
| /emergencies | emergencies.html | Tool III. Emergencies in Force |
| /ask-for-the-record | ask-for-the-record.html | Tool IV. A public records letter builder |
| /permission-slips | permission-slips.html | Tool V. Find the license your work needs |
| /library | library.html | The Library |
| /faq | faq.html | Questions and answers |
| /press | press.html | Press, with every logo and The Midnight Ride's Substack images. The files are in **img/logos/**. |
| /join | join.html | Join The Revere Society |
| /roll | roll.html | Answer the roll, open each April 18 for a week |
| /posts | posts.html | The Posts |
| /tip | tip.html | Send a Tip |
| /contact | contact.html | Write to us |
| /privacy and /terms | privacy.html, terms.html | Privacy policy and terms of use |
| /links | links.html | The page for every social bio |
| /welcome, /subscribed, /message-sent, /tip-received | the matching .html files | Where each form lands |
| (any address that doesn't exist) | 404.html | Page not found |

principles.html only forwards old links to /principles/. Leave it in place.

## Changing a page

1. Open the page's file in this repository on GitHub (for example **about.html**).
2. Click the pencil icon, make the change, and click **Commit changes**.
3. Wait a minute or two and refresh the site.

Every page is plain HTML. The styles are in **css/site.css** and the small script is in **js/site.js**. For anything bigger than a word or two, ask Claude to make the change, since the pages are built from one set of templates.

## The social bio link

Put **reveresociety.org/links** in the bio on every platform. It opens a page made for phones, with one button for each part of the site.

## The five tools

### What updates itself

Have Your Say, its counts of laws and rules, and Emergencies in Force update themselves. A GitHub Action named **Refresh the watch** runs twice a day, at 10:41 and 22:41 UTC. GitHub sometimes skips scheduled runs, so a scheduled check at 5:13 a.m. Central starts it whenever it has not run successfully in the past 14 hours. It reads the Federal Register, GovInfo, and Congress.gov, saves what it finds in the **data** folder, and publishes the site again. New emergencies, renewals, and ended emergencies are picked up from the Federal Register on their own.

To see that it ran:

1. Open this repository on GitHub and click the **Actions** tab.
2. Each morning's run shows a green check. A red X means a government site was down. It tries again the next morning.
3. If the runs stay red for a week, ask Claude to "fix the morning refresh".

To run it right now:

1. Click the **Actions** tab, then **Refresh the watch** on the left.
2. Click **Run workflow**, then the green **Run workflow** button.
3. Wait about two minutes for the green check, then refresh the site.

### What gets checked by hand

Lock It Down's links and Ask for the Record's state laws each show the date they were checked. Permission Slips sends people to the Labor Department's License Finder, which the Labor Department keeps current. Every six months, ask Claude to "check the five tools". Once a year, ask Claude to "check the emergencies against the Brennan Center".

### A Congress.gov key (optional)

The count of laws works without a key. A free key makes it more reliable.

1. Go to **api.congress.gov/sign-up**, fill in your name and email, and submit. The key arrives by email.
2. In this repository on GitHub, click **Settings**, then **Secrets and variables**, then **Actions**.
3. Click **New repository secret**. Name it **CONGRESS_API_KEY**, paste the key, and click **Add secret**.

### Before Claude rebuilds the site

The morning refresh changes the files in **data**. Claude copies that folder from this repository into the build before publishing, so a rebuild never rolls the data back.

## Members

Nothing here needs you. Each new member arrives as a "New name on the roll" email with their name, email address, ZIP code, the things they chose to do, and that they took the pledge. Each April 18 the roll opens on the site for a week by itself, and every answer arrives as an "Answered the roll" email.

The form service is free for 250 emails a month. If joins and answers to the roll ever pass that, Web3Forms stops taking new ones until the next month, and its paid plan takes thousands.

## The forms

Web3Forms emails every submission to the Society's inbox, from the join form, the roll, Send a Tip, and Write to us. The access key is in **js/config.js**. Web3Forms marks it as safe to show in a public page. To send the forms somewhere else, make a new key at web3forms.com and paste it between the quote marks in that file.

The Midnight Ride's signup forms on the home page and the newsletter page post straight to Substack (see below). When someone joins with the newsletter box ticked, the site sends their address to Substack as well.

## The domain

The domain is registered at GoDaddy. Its DNS records point at GitHub Pages:

- Four **A** records for **@**: 185.199.108.153, 185.199.109.153, 185.199.110.153 and 185.199.111.153
- One **CNAME** record for **www**: dukewilder.github.io

The **CNAME** file in this repository tells GitHub the site's address. Keep it, and keep the hidden **.nojekyll** file too.

## The email address

contact@reveresociety.org is live. The footer, the press page, the contact page, and the policies all list it.

## The Midnight Ride on Substack

The Midnight Ride lives at **midnightride.reveresociety.org**, a Substack publication on the Society's own domain. Substack sends each issue, keeps the subscriber list, and sends every new subscriber a confirmation email. Its dashboard is at reveresoc.substack.com/publish.

Everything is set up and ready for the first issue:

- **Name and description.** The publication is named The Midnight Ride and filed under U.S. Politics and History. Its short description and introduction come from the brand book.
- **The site.** It runs Substack's Letter theme on Midnight. It has Lantern buttons and links, Libre Baskerville type, the Parchment wordmark, the two-lantern logo, square capital buttons, drop caps, and links to the previous and next issue.
- **Navigation.** Home, The Revere Society (a link to reveresociety.org), Archive, and About. The Notes tab is hidden until there are notes to show. The homepage links to Join The Revere Society, The Five Principles, Take Action, and Why Revere.
- **Pages.** The About page is written, the welcome page is on Midnight with the seal, and the privacy policy points to this site's.
- **Email.** Issues come from The Midnight Ride with the navy banner on top and a footer that carries the sign-off and the links to join and follow. Welcome emails for new and imported subscribers and the page people see when they unsubscribe are written. Replies and reader email go to contact@reveresociety.org.
- **Community.** Comments are on under posted rules. Readers must confirm their address, the subscriber count stays hidden, and AI tools may read the posts.

Still yours to do, whenever you like:

1. The **"How I make this" statement** (Settings, Details) is blank. Substack shows it when someone checks a post for AI text.
2. The **mailing address** (Settings, Details) is Substack's own in San Francisco. Every email prints it at the bottom until you put in yours or a PO box.
3. Substack's emails draw buttons and quote bars in Substack's own orange. The site's colors do not reach email and Substack's settings have no control for them, so the banner carries the brand, and plain links read better in an issue than Substack's buttons.
4. When an issue has no picture of its own, add **ride-social.png** as its social preview in the post's settings before you publish.

| File | Where it is in Substack |
| --- | --- |
| ride-logo.png | Publication logo. Substack also uses it as the browser tab icon and the link preview. |
| ride-wordmark-parchment.png | Wordmark at the top of the site. ride-wordmark-navy.png is for a light theme. |
| ride-email-banner.png | Email banner, at the top of every issue. ride-email-banner-light.png is the same on a clear ground. |
| ride-cover.png | Cover photo, the seal at the top of the welcome page new readers see first. |
| ride-social.png | An issue's social preview image when the issue has no picture of its own. |

Every image is on the press page (reveresociety.org/press, under The Midnight Ride) and in **img/logos/**.
