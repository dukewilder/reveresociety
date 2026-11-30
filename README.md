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
| /take-action | take-action.html | Keep the watch, with all five tools |
| /lock-it-down | lock-it-down.html | Tool I. Ten steps to protect your identity, money and privacy |
| /have-your-say | have-your-say.html | Tool II. Federal rules open for public comment |
| /emergencies | emergencies.html | Tool III. Emergencies in force |
| /ask-for-the-record | ask-for-the-record.html | Tool IV. A public records letter builder |
| /permission-slips | permission-slips.html | Tool V. Find the license your work needs |
| /library | library.html | Read the originals |
| /faq | faq.html | Questions and answers |
| /press | press.html | Press. The logo files are in **img/logos/**. |
| /join | join.html | Join the Society |
| /posts | posts.html | The posts a member can take |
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

## The five tools

### What updates itself

Have your say, its counts of laws and rules, and Emergencies in force update themselves. A GitHub Action named **Refresh the watch** runs every morning before 6 a.m. Central. It reads the Federal Register, GovInfo and Congress.gov, saves what it finds in the **data** folder and publishes the site again. New emergencies, renewals and ended emergencies are picked up from the Federal Register on their own.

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

1. Go to **api.congress.gov/sign-up**, fill in your name and email and submit. The key arrives by email.
2. In this repository on GitHub, click **Settings**, then **Secrets and variables**, then **Actions**.
3. Click **New repository secret**. Name it **CONGRESS_API_KEY**, paste the key and click **Add secret**.

### Before Claude rebuilds the site

The morning refresh changes the files in **data**. Claude copies that folder from this repository into the build before publishing, so a rebuild never rolls the data back.

## Members

Each "New name on the roll" email shows the new member's name, email address, ZIP code, post, whether they want a partner and that they took the pledge. Keep every member in one spreadsheet, one row each, with the date they joined.

1. **Partners.** When two members with the same post and nearby ZIP codes have both asked for a partner, send one email to both of them with their first names and email addresses, introducing them.
2. **Word to a post.** When a vote, a rule or an emergency touches a post, email the members who hold it, with their addresses in the BCC line.
3. **The roll call.** On April 18, email every member and ask what their post saw that year. Gather the answers into an issue of The Midnight Ride.
4. **Changes.** When a member writes to change a post or leave, update or delete their row.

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
