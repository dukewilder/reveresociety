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
| /emergencies | emergencies.html | Tool III. Emergencies in force |
| /ask-for-the-record | ask-for-the-record.html | Tool IV. A public records letter builder |
| /permission-slips | permission-slips.html | Tool V. Find the license your work needs |
| /library | library.html | The Library |
| /faq | faq.html | Questions and answers |
| /press | press.html | Press, with every logo and The Midnight Ride's Substack images. The files are in **img/logos/**. |
| /join | join.html | Join The Revere Society |
| /roll | roll.html | Answer the roll, open each April 18 for a week |
| /posts | posts.html | The posts a member can take |
| /tip | tip.html | Send a tip |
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

Have your say, its counts of laws and rules, and Emergencies in force update themselves. A GitHub Action named **Refresh the watch** runs every morning before 6 a.m. Central. It reads the Federal Register, GovInfo, and Congress.gov, saves what it finds in the **data** folder, and publishes the site again. New emergencies, renewals, and ended emergencies are picked up from the Federal Register on their own.

To see that it ran:

1. Open this repository on GitHub and click the **Actions** tab.
2. Each morning's run shows a green check. A red X means a government site was down. It tries again the next morning.
3. If the runs stay red for a week, ask Claude to "fix the morning refresh".

To run it right now:

1. Click the **Actions** tab, then **Refresh the watch** on the left.
2. Click **Run workflow**, then the green **Run workflow** button.
3. Wait about two minutes for the green check, then refresh the site.

### What gets checked by hand

Lock it down's links and Ask for the record's state laws each show the date they were checked. Permission slips sends people to the Labor Department's License Finder, which the Labor Department keeps current. Every six months, ask Claude to "check the five tools". Once a year, ask Claude to "check the emergencies against the Brennan Center".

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

Web3Forms emails every submission to the Society's inbox, from the join form, the roll, The Midnight Ride signup, Send a tip, and Write to us. The access key is in **js/config.js**. Web3Forms marks it as safe to show in a public page. To send the forms somewhere else, make a new key at web3forms.com and paste it between the quote marks in that file.

The Midnight Ride's signup moves to Substack once the publication exists (see below).

## The domain

The domain is registered at GoDaddy. Its DNS records point at GitHub Pages:

- Four **A** records for **@**: 185.199.108.153, 185.199.109.153, 185.199.110.153 and 185.199.111.153
- One **CNAME** record for **www**: dukewilder.github.io

The **CNAME** file in this repository tells GitHub the site's address. Keep it, and keep the hidden **.nojekyll** file too.

## The email address

contact@reveresociety.org is live. The footer, the press page, the contact page, and the policies all list it.

## The Midnight Ride on Substack

Every image Substack asks for is ready, at the size Substack wants. They are on the press page (reveresociety.org/press, under The Midnight Ride) and in **img/logos/**. Download each one to your computer first: open it from the press page, then right-click the picture and choose **Save Image As**.

| File | Where it goes in Substack |
| --- | --- |
| ride-logo.png | Publication logo. Substack also uses it as the browser tab icon. |
| ride-wordmark-navy.png | Wordmark. It replaces the plain name at the top of the Substack site. Use ride-wordmark-parchment.png instead if you pick a dark theme. |
| ride-email-banner.png | Email banner, at the top of every issue. ride-email-banner-light.png is the same on a clear ground if you would rather have it light. |
| ride-cover.png | Cover photo, on the welcome page new readers see first. |
| ride-social.png | An issue's social preview image when the issue has no picture of its own. Add it in the post's settings before you publish. |

Once the email records have finished and you can sign up:

1. Go to **substack.com**, click **Start writing**, and sign up with contact@reveresociety.org.
2. Name the publication **The Midnight Ride**. For the address, try **reveresoc**, so it reads reveresoc.substack.com, the same handle as everywhere else.
3. For the short description, paste: A letter from The Revere Society on who holds power, what they are doing with it, and what free people can do about it.
4. Open the **Dashboard**, then **Settings**. Upload **ride-logo.png** where it says **Publication logo**.
5. Still in Settings, find **Wordmark** and **Cover photo**. They sit under **Branding**, or behind the button that opens the website theme editor. Upload **ride-wordmark-navy.png** and **ride-cover.png**. If you cannot find a setting, type its name into the search box at the top of Settings.
6. In the same place, set the accent color to **#0E1421**.
7. Click **Emails** in the left menu of Settings and upload **ride-email-banner.png** as the banner.
8. Set the sender name to **The Revere Society**.
9. Send yourself a test post and check the banner on your phone.

Then tell Claude the Substack address. Claude points the site's newsletter forms at it, so new subscribers land in Substack and nothing goes through your inbox. Anyone who signed up on the site before then arrived as a "New Midnight Ride subscriber" email. Ask Claude to turn those into a list, and import it in the Substack dashboard under **Subscribers** (type **Import** into the search box at the top of Settings if the button is not there).
