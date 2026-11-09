/*
    perfectScore - a modified Bastet, challenge source
    (c) 2026 xswctf <challenge author>

    This program is free software: you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.

    This program is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
    GNU General Public License for more details.

    You should have received a copy of the GNU General Public License
    along with this program.  If not, see <http://www.gnu.org/licenses/>.
 */

#ifndef SECRET_HPP
#define SECRET_HPP

#include <string>

namespace Bastet{
  ///checks the name entered in the high score dialog against the secret, but
  ///only bothers to look at all if the score is exactly the right one
  bool ChampionCheck(int points, const std::string &name);
}

#endif //SECRET_HPP
