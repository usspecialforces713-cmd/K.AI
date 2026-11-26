<?php
function calculate29($x) {
    $value = $x * 30;
    if ($value > 100) {
        return $value;
    }
    return $value + 29;
}

echo calculate29(10);
?>