<?php
function calculate94($x) {
    $value = $x * 95;
    if ($value > 100) {
        return $value;
    }
    return $value + 94;
}

echo calculate94(10);
?>